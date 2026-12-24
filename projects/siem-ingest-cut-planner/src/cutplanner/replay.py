"""Push each rule's test events, and each volume sample, through the chosen cuts."""

import itertools
import json
import random
import time
from contextvars import ContextVar

from . import sigma
from .model import LEVELS

HOLDS = 0.95
EXACT_UP_TO = 10
TRIALS = 2000
DEADLINE = ContextVar("deadline", default=None)


class TooLarge(Exception):
    pass


def check_time():
    """One visitor's huge files must not hold the shared process."""
    limit = DEADLINE.get()
    if limit is not None and time.monotonic() > limit:
        raise TooLarge("these files take too long to replay here: use fewer cuts per source or shorter tests")


def apply(cuts, event):
    """What a pipeline does to one event: (keep probability, event as indexed, archived, cuts that acted)."""
    keep, out, acted = 1.0, event, []
    for action in ("drop", "archive", "sample", "trim"):
        for cut in cuts:
            if cut["action"] != action:
                continue
            if cut["where"] is not None and not sigma.matches(cut["where"], event):
                continue
            if action == "trim":
                if not any(f in out for f in cut["fields"]):
                    continue
                out = {k: v for k, v in out.items() if k not in cut["fields"]}
            acted.append(cut["id"])
            if action == "drop":
                return 0.0, out, False, acted
            if action == "archive":
                return 0.0, out, True, acted
            if action == "sample":
                keep /= cut["keep_one_in"]
    return keep, out, False, acted


def _fires(rule, events):
    hits = [(ts, e) for ts, e in events
            if rule.condition({n: sigma.matches(s, e) for n, s in rule.selections.items()})]
    corr = rule.correlation
    if not corr:
        return bool(hits)
    groups = {}
    for ts, e in hits:
        if all(e.get(g) is not None for g in corr["group"]):
            groups.setdefault(tuple(str(e[g]) for g in corr["group"]), []).append((ts, e))
    for rows in groups.values():
        rows.sort(key=lambda r: r[0])
        for start, (t0, _) in enumerate(rows):
            window = [e for t, e in rows[start:] if t - t0 <= corr["seconds"]]
            if corr["type"] == "value_count":
                size = len({str(e[corr["field"]]) for e in window if e.get(corr["field"]) is not None})
            else:
                size = len(window)
            if size >= corr["gte"]:
                return True
    return False


def probability(rule, case, cuts):
    """Chance the rule fires on this test case once the cuts are applied.

    Many sets of cuts do the same thing to a test's events, so results are remembered by that effect.
    """
    sure, unsure, effect = [], [], []
    for ts, event in case["events"]:
        keep, out, _, _ = apply(cuts, event)
        effect.append((keep, len(out) if len(out) == len(event) else tuple(out)))
        if keep >= 1:
            sure.append((ts, out))
        elif keep > 0:
            unsure.append((ts, out, keep))
    check_time()
    key = (id(case), tuple(effect))
    if key not in rule.memo:
        rule.memo[key] = _chance(rule, sure, unsure)
    return rule.memo[key]


def _chance(rule, sure, unsure):
    if not unsure:
        return 1.0 if _fires(rule, sure) else 0.0
    if not rule.correlation:
        if _fires(rule, sure):
            return 1.0
        miss = 1.0
        for ts, out, keep in unsure:
            if _fires(rule, [(ts, out)]):
                miss *= 1 - keep
        return 1 - miss
    # More events never stop a count from being reached, so these two ends need no sampling.
    if _fires(rule, sure):
        return 1.0
    if not _fires(rule, sure + [(t, o) for t, o, _ in unsure]):
        return 0.0
    if len(unsure) <= EXACT_UP_TO:
        total = 0.0
        for survived in itertools.product((0, 1), repeat=len(unsure)):
            check_time()
            weight = 1.0
            for alive, (_, _, keep) in zip(survived, unsure):
                weight *= keep if alive else 1 - keep
            if _fires(rule, sure + [(t, o) for alive, (t, o, _) in zip(survived, unsure) if alive]):
                total += weight
        return total
    rng = random.Random(7)
    hits = 0
    for _ in range(TRIALS):
        check_time()
        hits += _fires(rule, sure + [(t, o) for t, o, keep in unsure if rng.random() < keep])
    return hits / TRIALS


def volume(source, cuts):
    """(GB/day still indexed, GB/day archived), measured on the sample events of each stratum."""
    indexed = archived = 0.0
    for stratum in source["strata"]:
        total = sum(len(json.dumps(e)) for e in stratum["samples"])
        for event in stratum["samples"]:
            keep, out, cold, _ = apply(cuts, event)
            share = stratum["gb"] * len(json.dumps(event)) / total
            if cold:
                archived += stratum["gb"] * len(json.dumps(out)) / total
            elif keep:
                # A dropped field shrinks the event by its share of the bytes.
                indexed += share * keep * len(json.dumps(out)) / len(json.dumps(event))
    return indexed, archived


def judge(rule, source, cuts):
    """One rule under one set of cuts on its own source."""
    if source is None:
        return {"status": "failing", "probability": 0.0, "note": "Its log source is not in the sources file."}
    alerts = [c for c in rule.tests if c["expect"] == "alert"]
    if not alerts:
        affected = volume(source, cuts) != volume(source, [])
        return {"status": "unproven", "probability": None, "affected": affected,
                "note": "It has no test case, so no cut on its log source can be cleared."}
    for case in rule.tests:
        p = probability(rule, case, [])
        if (case["expect"] == "alert" and p < HOLDS) or (case["expect"] == "quiet" and p > 1 - HOLDS):
            return {"status": "failing", "probability": p,
                    "note": f"Test '{case['name']}' fails before any cut.{_missing(rule, case)}"}
    worst = min(alerts, key=lambda c: probability(rule, c, cuts))
    p = probability(rule, worst, cuts)
    if p < HOLDS:
        return {"status": "lost", "probability": round(p, 4), "note": f"Test '{worst['name']}' no longer fires.",
                "evidence": _evidence(rule, worst, cuts)}
    for case in rule.tests:
        if case["expect"] == "quiet" and probability(rule, case, cuts) > 1 - HOLDS:
            return {"status": "noisy", "probability": p, "note": f"It now fires on the harmless case '{case['name']}'.",
                    "evidence": _evidence(rule, case, cuts)}
    return {"status": "holds", "probability": round(p, 4),
            "note": f"Still fires on: {', '.join(c['name'] for c in alerts)}."}


def _missing(rule, case):
    """A renamed field is the usual reason a rule is dead: name the ones no test event carries."""
    gone = sorted(str(f) for f in rule.fields if not any(f in e for _, e in case["events"]))
    return f" The rule reads {', '.join(gone)}, which no event of that test has." if gone else ""


def _needs(rule):
    corr = rule.correlation
    if not corr:
        return None
    what = f"different values of {corr['field']}" if corr["type"] == "value_count" else "events"
    same = f" for the same {' and '.join(corr['group'])}" if corr["group"] else ""
    return f"{corr['gte']} {what} within {corr['span']}{same}"


def _evidence(rule, case, cuts):
    """The first test event a cut touches in a way this rule can see."""
    fallback = None
    left = sum(apply(cuts, event)[0] for _, event in case["events"])
    for _, event in case["events"]:
        keep, out, _, acted = apply(cuts, event)
        if not acted:
            continue
        trimmed = sorted(set(event) - set(out))
        item = {"test": case["name"], "event": event, "cuts": acted, "keep": keep,
                "removed_fields": trimmed, "events_in_test": len(case["events"]),
                "needs": _needs(rule), "expected_events": round(left, 2)}
        if keep < 1 or rule.fields & set(trimmed):
            return item
        fallback = fallback or item
    return fallback


def working(ws):
    """Verdicts with no cuts at all, and how much each rule is worth protecting."""
    sources = {s["id"]: s for s in ws.sources}
    base = {r.title: judge(r, sources.get(r.source), []) for r in ws.rules}
    detectors = {}
    for r in ws.rules:
        if base[r.title]["status"] in ("holds", "unproven"):
            for t in r.techniques:
                detectors[t] = detectors.get(t, 0) + 1
    weight = {r.title: LEVELS[r.level] * (2 if any(detectors.get(t) == 1 for t in r.techniques) else 1)
              for r in ws.rules}
    return base, weight


def is_loss(verdict):
    return verdict["status"] in ("lost", "noisy") or (verdict["status"] == "unproven" and verdict["affected"])


def evaluate(ws, selected):
    chosen = [c for c in ws.cuts if c["id"] in set(selected)]
    sources = {s["id"]: s for s in ws.sources}
    base, weight = working(ws)
    by_source = {sid: [c for c in chosen if c["source"] == sid] for sid in sources}
    rows, indexed, archived, before = [], 0.0, 0.0, 0.0
    source_rows = []
    for sid, source in sources.items():
        was = volume(source, [])[0]
        now, cold = volume(source, by_source[sid])
        before, indexed, archived = before + was, indexed + now, archived + cold
        source_rows.append({"id": sid, "name": source["name"], "retain": source["retain"],
                            "before": round(was, 1), "after": round(now, 1)})
    for r in ws.rules:
        verdict = judge(r, sources.get(r.source), by_source.get(r.source, []))
        rows.append({"title": r.title, "level": r.level, "source": r.source, "techniques": r.techniques,
                     "weight": weight[r.title], **verdict})
    lost = [r["title"] for r in rows if is_loss(r) and r["status"] != "unproven"]
    not_cleared = [r["title"] for r in rows if is_loss(r) and r["status"] == "unproven"]
    covered = {t for r in ws.rules if base[r.title]["status"] == "holds" for t in r.techniques}
    still = {t for r in rows if r["status"] == "holds" for t in r["techniques"]}
    unknown = {t for r in rows if r["status"] == "unproven" for t in r["techniques"]}
    breaks = [c["id"] for c in chosen if forbidden(c, sources[c["source"]])]
    return {
        "selected": [c["id"] for c in chosen],
        "gb_before": round(before, 1), "gb_per_day": round(indexed, 1),
        "archived_gb_per_day": round(archived, 1),
        "archive_usd_per_year": round(archived * 365 * ws.contract["archive_usd_per_gb"], 2),
        "rules": rows, "sources": source_rows, "lost": lost, "not_cleared": not_cleared,
        "techniques_covered_before": len(covered),
        "techniques_dark": sorted(covered - still - unknown), "retention_breaks": breaks,
    }


def forbidden(cut, source):
    return source["retain"] and cut["action"] in ("drop", "sample")
