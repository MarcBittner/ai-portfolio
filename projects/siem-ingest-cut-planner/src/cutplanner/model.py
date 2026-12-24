"""Read the three YAML files a team already has or can write: rules, sources with volumes, and cuts."""

import json
import re
from dataclasses import dataclass, field

import yaml

from . import sigma

LEVELS = {"informational": 1, "low": 1, "medium": 2, "high": 4, "critical": 8}
ACTIONS = ("drop", "archive", "sample", "trim")
MAX_TEXT = 200_000
MAX_RULES, MAX_SOURCES, MAX_CUTS, MAX_CUTS_PER_SOURCE = 80, 30, 40, 8


class InputError(ValueError):
    pass


class NoAlias(yaml.SafeLoader):
    """Aliases let a few lines expand to gigabytes, so they are refused."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise InputError("YAML aliases (*name) are not accepted")
        return super().compose_node(parent, index)


@dataclass
class Rule:
    title: str
    level: str
    source: str
    techniques: list
    selections: dict
    condition: object
    correlation: dict | None
    tests: list
    fields: set = field(default_factory=set)
    memo: dict = field(default_factory=dict)


@dataclass
class Workspace:
    contract: dict
    sources: list
    cuts: list
    proposed: list
    rules: list


def _docs(text, name):
    if len(text) > MAX_TEXT:
        raise InputError(f"{name}: larger than {MAX_TEXT // 1000} KB")
    try:
        docs = [d for d in yaml.load_all(text, Loader=NoAlias) if d is not None]
        json.dumps(docs, allow_nan=False)  # dates, .nan, sets and non-string keys would break the replay later
    except InputError as e:
        raise InputError(f"{name}: {e}") from None
    except (yaml.YAMLError, RecursionError) as e:
        mark = getattr(e, "problem_mark", None)
        at = f" at line {mark.line + 1}" if mark else ""
        raise InputError(f"{name}: not valid YAML{at}") from None
    except (TypeError, ValueError):
        raise InputError(f"{name}: not valid YAML for this tool (quote dates and odd keys)") from None
    return docs


def _need(cond, message):
    if not cond:
        raise InputError(message)


def _known(item, allowed, where):
    """A misspelled key must not be skipped: 'were' for 'where' would drop a whole log source."""
    odd = [str(k) for k in item if k not in allowed]
    _need(not odd, f"{where}: unknown key '{odd[0][:40] if odd else ''}' (known: {', '.join(allowed)})")


def _number(value, message, low=0.0, high=1e9):
    _need(isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high, message)
    return float(value)


def _seconds(span):
    m = re.fullmatch(r"(\d{1,6})([smhd])", str(span))
    _need(m, f"correlation: timespan '{span}' must look like 30s, 10m, 1h or 1d")
    return int(m[1]) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[m[2]]


def _events(raw, where):
    """Expand _repeat/_step/_vary so a burst can be written in one line."""
    _need(isinstance(raw, list) and raw, f"{where}: events must be a non-empty list")
    out, clock = [], 0
    for item in raw:
        _need(isinstance(item, dict), f"{where}: each event is a map of field: value")
        event = dict(item)
        repeat, step = event.pop("_repeat", 1), event.pop("_step", 1)
        vary = event.pop("_vary", None)
        _need(vary is None or isinstance(vary, str), f"{where}: _vary must be one field name")
        _need(isinstance(repeat, int) and 1 <= repeat <= 100, f"{where}: _repeat must be 1 to 100")
        step = _number(step, f"{where}: _step must be seconds", 0, 1e6)
        ts = _number(event.pop("ts", clock), f"{where}: ts must be seconds", 0, 1e9)
        for i in range(repeat):
            one = dict(event)
            if vary:
                one[vary] = f"{event.get(vary, 'v')}{i + 1}"
            out.append((ts + i * step, one))
        clock = out[-1][0] + step
        _need(len(out) <= 200, f"{where}: more than 200 events")
    return out


def _rule(doc, n):
    _need(isinstance(doc, dict) and doc.get("title"), f"rules: document {n} has no title")
    title = str(doc["title"])[:120]
    where = f"rule '{title}'"
    logsource, detection = doc.get("logsource"), doc.get("detection")
    _need(isinstance(logsource, dict) and logsource.get("product")
          and (logsource.get("service") or logsource.get("category")),
          f"{where}: logsource needs product and service (or category)")
    source = f"{logsource['product']}.{logsource.get('service') or logsource['category']}"
    _need(isinstance(detection, dict) and "condition" in detection, f"{where}: detection needs a condition")
    selections = {str(k): v for k, v in detection.items() if k != "condition"}
    _need("timeframe" not in selections, f"{where}: timeframe is not supported, use correlation with timespan")
    level = str(doc.get("level", "medium"))
    _need(level in LEVELS, f"{where}: level must be one of {', '.join(LEVELS)}")
    try:
        for name, sel in selections.items():
            sigma.check_selection(sel, name)
        condition = sigma.compile_condition(detection["condition"], list(selections))
    except sigma.SigmaError as e:
        raise InputError(f"{where}: {e}") from None
    used = set().union(*(sigma.fields(s) for s in selections.values())) if selections else set()

    corr = doc.get("correlation")
    if corr is not None:
        _need(isinstance(corr, dict) and corr.get("type") in ("event_count", "value_count"),
              f"{where}: correlation type must be event_count or value_count")
        _known(corr, ("type", "group-by", "timespan", "gte", "field"), f"{where}: correlation")
        _need(corr.get("field") is None or isinstance(corr["field"], str),
              f"{where}: correlation field must be one field name")
        group = corr.get("group-by", [])
        _need(isinstance(group, list), f"{where}: group-by must be a list")
        _need(corr["type"] == "event_count" or corr.get("field"), f"{where}: value_count needs a field")
        corr = {"type": corr["type"], "group": [str(g) for g in group], "field": corr.get("field"),
                "seconds": _seconds(corr.get("timespan")), "span": corr["timespan"],
                "gte": int(_number(corr.get("gte"), f"{where}: correlation needs gte", 1, 200))}
        used |= set(corr["group"]) | ({corr["field"]} if corr["field"] else set())

    tests = []
    raw_tests = doc.get("tests") or []
    _need(isinstance(raw_tests, list) and len(raw_tests) <= 10, f"{where}: tests is a list of up to 10 cases")
    for case in raw_tests:
        _need(isinstance(case, dict), f"{where}: each test has a name and events")
        _known(case, ("name", "expect", "events"), f"{where}: test")
        expect = case.get("expect", "alert")
        _need(expect in ("alert", "quiet"), f"{where}: expect must be alert or quiet")
        tests.append({"name": str(case.get("name", "test"))[:80], "expect": expect,
                      "events": _events(case.get("events"), where)})
    tags = doc.get("tags") or []
    _need(isinstance(tags, list), f"{where}: tags must be a list")
    techniques = [str(t)[7:].upper() for t in tags if re.fullmatch(r"attack\.t\d{4}(\.\d{3})?", str(t).lower())]
    return Rule(title, level, source, techniques, selections,
                condition, corr, tests, used)


def _sources(docs):
    _need(len(docs) == 1 and isinstance(docs[0], dict), "sources: one document with contract and sources")
    contract, sources = docs[0].get("contract"), docs[0].get("sources")
    _need(isinstance(contract, dict) and isinstance(contract.get("tiers"), dict) and contract["tiers"],
          "sources: contract needs tiers as {GB per day: annual price}")
    _known(contract, ("tiers", "renews_in_days", "growth_pct", "archive_usd_per_gb", "current_tier",
                      "budget_tier"), "sources: contract")
    tiers = {}
    for k, v in contract["tiers"].items():
        _need(re.fullmatch(r"[1-9][0-9]{0,8}", str(k)), "sources: contract tiers are keyed by whole GB per day")
        tiers[int(k)] = _number(v, "sources: contract tier prices must be numbers")
    clean = {"tiers": dict(sorted(tiers.items()))}
    for key, default in (("renews_in_days", 0), ("growth_pct", 0), ("archive_usd_per_gb", 0),
                         ("current_tier", max(tiers)), ("budget_tier", max(tiers))):
        clean[key] = _number(contract.get(key, default), f"sources: contract {key} must be a number")
    for key in ("current_tier", "budget_tier"):
        _need(clean[key] in tiers, f"sources: contract {key} must be one of the tiers")
        clean[key] = int(clean[key])

    _need(isinstance(sources, list) and 0 < len(sources) <= MAX_SOURCES, "sources: list 1 to 30 sources")
    out = []
    for s in sources:
        _need(isinstance(s, dict) and s.get("id"), "sources: every source needs an id like product.service")
        sid = str(s["id"])
        _known(s, ("id", "name", "retain", "strata"), f"source {sid}")
        _need(isinstance(s.get("retain", False), bool), f"source {sid}: retain must be true or false")
        strata = s.get("strata")
        _need(isinstance(strata, list) and 0 < len(strata) <= 20, f"source {sid}: list 1 to 20 strata")
        rows = []
        for t in strata:
            _need(isinstance(t, dict), f"source {sid}: a stratum has name, gb_per_day and samples")
            _known(t, ("name", "gb_per_day", "samples"), f"source {sid}: stratum")
            samples = t.get("samples")
            _need(isinstance(samples, list) and 0 < len(samples) <= 20
                  and all(isinstance(e, dict) and e for e in samples),
                  f"source {sid}: each stratum needs 1 to 20 sample events")
            rows.append({"name": str(t.get("name", "events"))[:80], "samples": samples,
                         "gb": _number(t.get("gb_per_day"), f"source {sid}: gb_per_day must be a number")})
        out.append({"id": sid, "name": str(s.get("name", sid))[:80], "retain": s.get("retain", False),
                    "strata": rows})
    _need(len({s["id"] for s in out}) == len(out), "sources: two sources share an id")
    return clean, out


def _cuts(docs, source_ids):
    _need(len(docs) == 1 and isinstance(docs[0], dict) and isinstance(docs[0].get("cuts"), list),
          "cuts: one document with a list called cuts")
    raw = docs[0]["cuts"]
    _need(len(raw) <= MAX_CUTS, f"cuts: at most {MAX_CUTS}")
    out = []
    for c in raw:
        _need(isinstance(c, dict) and c.get("id"), "cuts: every cut needs an id")
        cid = str(c["id"])[:40]
        _known(c, ("id", "title", "source", "action", "where", "keep_one_in", "fields"), f"cut {cid}")
        source, action = str(c.get("source")), c.get("action")
        _need(source in source_ids, f"cut {cid}: source '{source}' is not in the sources file")
        _need(action in ACTIONS, f"cut {cid}: action must be one of {', '.join(ACTIONS)}")
        cut = {"id": cid, "title": str(c.get("title", cid))[:100], "source": source, "action": action,
               "where": c.get("where"), "keep_one_in": None, "fields": []}
        if cut["where"] is not None:
            try:
                sigma.check_selection(cut["where"], f"cut {cid}")
            except sigma.SigmaError as e:
                raise InputError(str(e)) from None
        if action == "sample":
            n = c.get("keep_one_in")
            _need(isinstance(n, int) and 2 <= n <= 1000, f"cut {cid}: sample needs keep_one_in from 2 to 1000")
            cut["keep_one_in"] = n
        if action == "trim":
            _need(isinstance(c.get("fields"), list) and c["fields"], f"cut {cid}: trim needs a list of fields")
            cut["fields"] = [str(f) for f in c["fields"]]
        out.append(cut)
    ids = [c["id"] for c in out]
    _need(len(set(ids)) == len(ids), "cuts: two cuts share an id")
    for sid in source_ids:
        _need(sum(c["source"] == sid for c in out) <= MAX_CUTS_PER_SOURCE,
              f"cuts: at most {MAX_CUTS_PER_SOURCE} on one source ({sid})")
    proposed = docs[0].get("proposed") or []
    _need(isinstance(proposed, list) and all(str(p) in ids for p in proposed),
          "cuts: proposed must list cut ids from this file")
    return out, [str(p) for p in proposed]


def load(rules_text, sources_text, cuts_text):
    contract, sources = _sources(_docs(sources_text, "sources"))
    cuts, proposed = _cuts(_docs(cuts_text, "cuts"), [s["id"] for s in sources])
    docs = _docs(rules_text, "rules")
    _need(0 < len(docs) <= MAX_RULES, f"rules: 1 to {MAX_RULES} Sigma documents separated by ---")
    rules = [_rule(d, n) for n, d in enumerate(docs, 1)]
    _need(len({r.title for r in rules}) == len(rules), "rules: two rules share a title")
    return Workspace(contract, sources, cuts, proposed, rules)
