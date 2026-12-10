"""Rules-path eval, per class, with a release gate on the core set.  python -m meeting_context.evals"""
from __future__ import annotations

from . import evalset, extract, redact, transcript

FLOOR = 0.9


def score(cases: list) -> dict:
    classes = {k: {"found": 0, "expected": 0, "wrong": 0} for k in ("decision", "action")}
    leaks, names, errors = [], 0, []
    for n, (raw, decisions, actions) in enumerate(cases, 1):
        lines = transcript.parse(raw)
        items = extract.rules(lines)
        for kind, want in (("decision", decisions), ("action", actions)):
            got = {i.line for i in items if i.kind == kind}
            c = classes[kind]
            c["found"] += len(got & want)
            c["expected"] += len(want)
            c["wrong"] += len(got - want)
            errors += [{"case": n, "kind": kind, "line": x, "error": "missed"} for x in sorted(want - got)]
            errors += [{"case": n, "kind": kind, "line": x, "error": "false alarm"} for x in sorted(got - want)]
        table = redact.aliases(lines)
        redacted, _ = redact.apply(lines)
        text = " ".join(f"{x.speaker} {x.text}" for x in redacted)
        names += len(table)
        leaks += [name for name in table if name in text.split()]
    for c in classes.values():
        c["recall"] = round(c["found"] / c["expected"], 2) if c["expected"] else None
        c["precision"] = round(c["found"] / (c["found"] + c["wrong"]), 2) if c["found"] + c["wrong"] else None
    return {"transcripts": len(cases), "classes": classes, "errors": errors, "names_checked": names, "name_leaks": leaks}


def report() -> dict:
    core, hard = score(evalset.CORE), score(evalset.HARD)
    failures = [f"{k} {m} {c[m]}" for k, c in core["classes"].items() for m in ("recall", "precision") if c[m] is None or c[m] < FLOOR]
    failures += [f"name leaked: {x}" for x in core["name_leaks"]]
    return {"core": core, "hard": hard, "gate": "fail" if failures else "pass", "failures": failures}


def main() -> int:
    r = report()
    for name in ("core", "hard"):
        s = r[name]
        print(f"{name}: {s['transcripts']} transcripts, name leaks {len(s['name_leaks'])}/{s['names_checked']}")
        for k, c in s["classes"].items():
            print(f"  {k:8} found {c['found']}/{c['expected']}  false alarms {c['wrong']}")
    print("gate:", r["gate"], r["failures"] or "")
    return 0 if r["gate"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
