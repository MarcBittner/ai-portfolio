import json
import re
import time
from collections import OrderedDict
from functools import lru_cache

from pilotdesk import model, normalize, rules
from pilotdesk.data import LABELS, REPORTS, REQUIRED, SCHEMA, TECHNIQUES, generate, incidents

TEMPLATES = {
    "encoded-powershell": {"source": "edr", "where": [{"field": "process", "op": "eq", "value": "powershell.exe"},
                                                      {"field": "cmdline", "op": "contains", "value": "-enc"}],
                           "group_by": "host", "window_s": 600, "min_count": 1},
    "password-spray": {"source": "idp", "where": [{"field": "action", "op": "eq", "value": "login"},
                                                  {"field": "outcome", "op": "eq", "value": "failure"}],
                       "group_by": "src_ip", "window_s": 1800, "min_count": 5},
    "cloud-key-backdoor": {"source": "cloud", "where": [{"field": "action", "op": "eq", "value": "CreateAccessKey"}],
                           "group_by": "user", "window_s": 3600, "min_count": 1},
}
KEYWORDS = {
    "encoded-powershell": ["powershell", "encoded", "base64", "macro", "-enc", "word"],
    "password-spray": ["spray", "password", "failed", "sign-in", "login", "accounts", "sso"],
    "cloud-key-backdoor": ["access key", "iam", "cloud", "key", "persist", "admin"],
}
BAD_MAPPINGS = {"edr": {"ts": "timestamp", "host": "ComputerName", "user": "UserId", "process": "ImageFileName",
                        "cmdline": "CommandLine", "parent": "ParentBaseFileName"},
                "idp": {"ts": "published", "user": "actor_alternateId", "src_ip": "client_userAgent", "action": "eventType",
                        "outcome": "outcome_result"},
                "cloud": {"ts": "eventTime", "user": "userName", "src_ip": "sourceIPAddress", "action": "eventName",
                          "outcome": "errorCode"}}
CRITERIA = {"recall": 0.8, "precision": 0.7, "alerts_per_day": 10}
_sessions: OrderedDict[str, dict] = OrderedDict()


@lru_cache(maxsize=4)
def raw(replay: str) -> dict:
    return generate(replay)


def session(sid: str) -> dict:
    sid = (sid or "anon")[:40]
    if sid not in _sessions:
        _sessions[sid] = {"maps": {}, "dbs": {}, "audit": []}
        while len(_sessions) > 200:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return _sessions[sid]


def db(s: dict, replay: str):
    if replay not in s["dbs"]:
        events = []
        for src, m in s["maps"].items():
            events += normalize.normalize(src, raw(replay)[src], m["mapping"])
        s["dbs"][replay] = rules.load(events)
    return s["dbs"][replay]


def overview() -> dict:
    r = raw("train")
    return {"sources": [{"id": k, "label": LABELS[k], "events": len(r[k]), "sample": normalize.sample_record(r[k]),
                         "required": REQUIRED[k]} for k in r],
            "schema": SCHEMA, "reports": {k: {"title": v["title"], "text": v["text"], "technique": v["technique"]} for k, v in REPORTS.items()},
            "incidents": incidents(r), "criteria": CRITERIA}


def status(sid: str) -> dict:
    s = session(sid)
    return {"onboarded": {k: {"by": v["by"], "mapping": v["mapping"]} for k, v in s["maps"].items()}, "audit": s["audit"]}


def _log(s: dict, what: str) -> None:
    s["audit"].append({"t": time.strftime("%H:%M:%S", time.gmtime()), "what": what})


def onboard(sid: str, source: str, use_model: bool, visitor: str, mapping: dict | None = None) -> dict:
    s = session(sid)
    sample = normalize.sample_record(raw("train")[source])
    if mapping is not None:
        problems = normalize.validate_mapping(source, mapping, sample)
        res = {"source": source, "mapping": mapping, "by": "manual", "sample": sample, "required": REQUIRED[source]}
        if problems:
            _log(s, f"refused mapping for {source}: {problems[0]}")
            return {**res, "accepted": False, "problems": problems}
    else:
        res = normalize.propose(source, sample, use_model, visitor)
    s["maps"][source] = {"mapping": res["mapping"], "by": res["by"]}
    s["dbs"].clear()
    evs = normalize.normalize(source, raw("train")[source][:3], res["mapping"])
    _log(s, f"onboarded {source} ({res['by']} mapping)")
    return {**res, "accepted": True, "problems": [], "normalized": [{k: v for k, v in e.items() if not k.startswith("_") and v != ""} for e in evs]}


def bad_mapping(sid: str, source: str) -> dict:
    return onboard(sid, source, False, "", BAD_MAPPINGS[source])


def _pick_report(text: str) -> str:
    t = text.lower()
    return max(KEYWORDS, key=lambda k: sum(w in t for w in KEYWORDS[k]))


def _renders(rule: dict) -> dict:
    return {"sql": rules.render_sql(rule), "spl": rules.render_spl(rule), "kql": rules.render_kql(rule)}


def _complete(rule: dict, tid: str) -> dict:
    return {"rule": rule, "technique": rules.attack_info(tid), "renders": _renders(rule)}


def draft(sid: str, report: str | None, text: str, use_model: bool, visitor: str) -> dict:
    s = session(sid)
    key = report if report in REPORTS else _pick_report(text or "")
    body = text.strip() or REPORTS[key]["text"]
    tid = REPORTS[key]["technique"]
    tpl = TEMPLATES[key]
    if tpl["source"] not in s["maps"]:
        return {"error": f"Onboard the {tpl['source']} source first: the detection needs its normalized fields.", "needs": tpl["source"]}
    out = {"report": key, "by": "template", "template": _complete(tpl, tid)}
    if use_model:
        system = ("You write one security detection as JSON. Reply with one JSON object only: "
                  '{"technique": "<MITRE ATT&CK id>", "rule": {"source": "edr|idp|cloud", "where": [{"field": F, "op": OP, "value": V}], '
                  '"group_by": G, "window_s": N, "min_count": N}}. '
                  f"Fields: {', '.join(rules.FIELDS)}. Operators: {', '.join(rules.OPS)} (in/not_in take a list). "
                  f"group_by: {', '.join(rules.GROUPS)}. "
                  "Sources: edr (process events: process, cmdline, parent), idp (sign-ins: action login, outcome success|failure, src_ip), "
                  "cloud (audit: action, target, self_target yes|no, net corp|vpn|external).")
        ans = model.chat(system, "Threat report: " + body[:400], visitor, 200)
        if "error" in ans:
            out["note"] = ans["error"]
        else:
            out.update(tier=ans["tier"], tier_label=ans["label"])
            v = model.parse_json(ans["text"])
            rule = v.get("rule") if v else None
            mtid = v.get("technique") if v else None
            problems = ["reply was not a JSON object with a rule"] if not isinstance(rule, dict) else rules.validate(rule)
            if not problems and mtid not in TECHNIQUES:
                problems.append(f"technique {mtid!r} is not a known ATT&CK id")
            elif not problems and TECHNIQUES[mtid]["source"] != rule["source"]:
                problems.append("technique and data source do not match")
            elif not problems and rule["source"] not in s["maps"]:
                problems.append(f"source {rule['source']} is not onboarded")
            if not problems:
                bt = rules.backtest(db(s, "train"), rule, mtid)
                if mtid != tid or bt["incidents_hit"] < 1 or bt["alert_count"] > rules.MAX_ALERTS_PER_DAY:
                    problems.append("the rule is for a different technique, finds no planted incident or is too noisy on the training day")
            if problems:
                out["note"] = "model rule refused: " + "; ".join(problems[:2])
            else:
                out.update(by="model", model_rule=_complete(rule, mtid))
    chosen = out.get("model_rule") or out["template"]
    out.update(chosen)
    out["technique_id"] = chosen["technique"]["id"]
    _log(s, f"drafted {key} ({out['by']})")
    return out


def backtest(sid: str, rule: dict, technique: str, replay: str) -> dict:
    s = session(sid)
    p = rules.validate(rule)
    if p:
        return {"error": "rule refused", "problems": p}
    if technique not in TECHNIQUES or rule["source"] not in s["maps"]:
        return {"error": f"source {rule['source']} is not onboarded or technique unknown"}
    res = rules.backtest(db(s, replay if replay in ("train", "holdout") else "train"), rule, technique)
    for a in res["alerts"]:
        a.pop("ids")
    res["replay"] = replay
    return res


def do_tune(sid: str, rule: dict, technique: str) -> dict:
    s = session(sid)
    p = rules.validate(rule)
    if p or rule["source"] not in s["maps"]:
        return {"error": "rule refused", "problems": p or ["source not onboarded"]}
    t = rules.tune(db(s, "train"), rule, technique)
    hold = rules.backtest(db(s, "holdout"), t["rule"], technique)
    for a in hold["alerts"]:
        a.pop("ids")
    t["train"].pop("alerts")
    _log(s, f"tuned {technique}: {len(t['edits'])} edits")
    return {"edits": t["edits"], "train": t["train"], "holdout": hold, **_complete(t["rule"], technique)}


def scorecard(sid: str, rule: dict, technique: str) -> dict:
    s = session(sid)
    p = rules.validate(rule)
    if p or technique not in TECHNIQUES:
        return {"error": "rule refused", "problems": p or ["unknown technique"]}
    onboarded = rule["source"] in s["maps"]
    crit = [{"name": f"{LABELS[rule['source']]} onboarded with every required field", "target": "yes", "value": "yes" if onboarded else "no",
             "pass": onboarded},
            {"name": "ATT&CK id matches the data source", "target": "yes", "value": technique,
             "pass": TECHNIQUES[technique]["source"] == rule["source"]}]
    if onboarded:
        bt = rules.backtest(db(s, "holdout"), rule, technique)
        crit += [{"name": "Recall on a day the rule was not tuned on", "target": f">= {CRITERIA['recall']}", "value": bt["recall"],
                  "pass": bt["recall"] >= CRITERIA["recall"]},
                 {"name": "Precision", "target": f">= {CRITERIA['precision']}", "value": bt["precision"],
                  "pass": bt["precision"] >= CRITERIA["precision"]},
                 {"name": "Alerts per day", "target": f"<= {CRITERIA['alerts_per_day']}", "value": bt["alert_count"],
                  "pass": bt["alert_count"] <= CRITERIA["alerts_per_day"]}]
    return {"criteria": crit, "pass": all(c["pass"] for c in crit)}


def _yaml_list(vals) -> str:
    return "[" + ", ".join(json.dumps(v) for v in vals) + "]"


def pr(sid: str, rule: dict, technique: str, report: str) -> dict:
    sc = scorecard(sid, rule, technique)
    if "error" in sc:
        return sc
    s = session(sid)
    if not sc["pass"]:
        _log(s, "PR preview refused: scorecard not met")
        return {"error": "PR refused: the pilot scorecard is not met", "scorecard": sc}
    slug = re.sub(r"[^a-z0-9]+", "-", f"{technique}-{report}".lower()).strip("-")
    info = TECHNIQUES[technique]
    title = REPORTS.get(report, {}).get("title", slug)
    rend = _renders(rule)
    bt_train = rules.backtest(db(s, "train"), rule, technique)

    def indent(text: str) -> str:
        return "\n".join("    " + ln for ln in text.splitlines())

    where = "\n".join(f"    - {{field: {c['field']}, op: {c['op']}, value: {json.dumps(c['value'])}}}" for c in rule["where"])
    distinct = f"  distinct: {{field: {rule['distinct_field']}, min: {rule.get('min_distinct', 1)}}}\n" if rule.get("distinct_field") else ""
    yml = (f"id: {slug}\ntitle: {title}\nattack: {{id: {technique}, name: {info['name']}, tactic: {info['tactic']}}}\n"
           f"source: {rule['source']}\nrule:\n  where:\n{where}\n  group_by: {rule['group_by']}\n"
           f"  window_s: {rule['window_s']}\n  min_count: {rule['min_count']}\n{distinct}"
           f"queries:\n  spl: |\n{indent(rend['spl'])}\n  kql: |\n{indent(rend['kql'])}\n")
    test = json.dumps({"replay": "train", "expect_incidents_hit": bt_train["incidents_hit"],
                       "max_alerts": max(bt_train["alert_count"] * 2, 3)}, indent=2)
    lines = "\n".join(f"- {'PASS' if c['pass'] else 'FAIL'}: {c['name']}: {c['value']} (target {c['target']})" for c in sc["criteria"])
    body = (f"## {title}\n\nATT&CK {technique} ({info['name']}), {info['tactic']}.\n\n### Pilot scorecard\n{lines}\n\n"
            "Rule drafted from a threat report, tested on sample logs of the customer's own sources.")
    _log(s, f"PR preview built for {slug}")
    return {"branch": f"detections/{slug}", "files": {f"detections/{slug}.yml": yml, f"tests/{slug}.test.json": test},
            "title": f"Add detection: {title}", "body": body, "scorecard": sc,
            "preview_only": True}
