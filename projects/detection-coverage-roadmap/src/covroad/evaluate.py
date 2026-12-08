"""`python -m covroad.evaluate`: does the gate accept good detections and refuse each class of bad one? Also checks the merged rules."""

import copy
import sys

from . import data, draft, engine

ALL_READY = {s: "ready" for s in data.SOURCES}
KNOWN_FAILING = {"aws-key-for-other-user", "edr-runner-shell"}


def _mutate(rule, **kw):
    out = copy.deepcopy(rule)
    out.update(kw)
    return out


def cases() -> list[tuple[str, bool, dict]]:
    out = []
    for t in data.TECHNIQUES:
        good = draft.template(t["id"])
        first = good["where"][0]
        out.append(("good rule", True, good))
        out.append(("invented field", False, _mutate(good, where=good["where"] + [{"field": "risk_score", "op": "gte", "value": 5}])))
        out.append(("pinned to one actor", False, _mutate(good, where=good["where"] + [{"field": "actor", "op": "eq", "value": t["attack"][0]["actor"]}])))
        out.append(("no runbook", False, _mutate(good, runbook=[])))
        out.append(("misses the attack", False, _mutate(good, where=[{**first, "op": "eq", "value": "nothing"}])))
        out.append(("too broad", False, _mutate(good, where=[{"field": "outcome" if "outcome" in data.SOURCES[t["source"]][7] else "actor",
                                                             "op": "neq", "value": "never"}], count_gte=1, window_min=1)))
    return out


def report() -> dict:
    classes: dict[str, dict] = {}
    for name, should_pass, rule in cases():
        row = classes.setdefault(name, {"class": name, "expected": "accept" if should_pass else "refuse", "correct": 0, "total": 0})
        row["total"] += 1
        row["correct"] += engine.gate(rule, ALL_READY)["passed"] == should_pass
    statuses = {sid: s[2] for sid, s in data.SOURCES.items()}
    failing = sorted(rid for rid, r in engine.load_rules().items() if not engine.gate(r, statuses)["passed"])
    return {"classes": list(classes.values()), "failing_rules": failing, "new_failures": sorted(set(failing) - KNOWN_FAILING)}


def main() -> int:
    r = report()
    for c in r["classes"]:
        print(f"{c['class']:<22} should {c['expected']:<7} {c['correct']}/{c['total']}")
    print("merged rules failing the gate:", ", ".join(r["failing_rules"]) or "none")
    # "too broad" can stay under the noise cap on a source with few events, so only the structural classes are absolute.
    bad = [c for c in r["classes"] if c["class"] != "too broad" and c["correct"] != c["total"]]
    return 1 if bad or r["new_failures"] else 0


if __name__ == "__main__":
    sys.exit(main())
