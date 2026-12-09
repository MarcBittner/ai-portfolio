"""Privacy eval: per-class identifier misses and clinical leaks, with a release gate on the core set.  python -m handoff_desk.evals"""
from __future__ import annotations

from . import clinical, evalset, redact

# Minimum recall per class on the core set; any clinical leak fails.
THRESHOLDS = {"SSN": 1.0, "MEMBER_ID": 1.0, "PHONE": 1.0, "EMAIL": 1.0, "DOB": 1.0, "NAME": 0.95, "ADDRESS": 1.0, "ZIP": 1.0, "DATE": 1.0}


def score(cases: list) -> dict:
    classes: dict[str, list[int]] = {}
    misses, leaks, phrases = [], [], 0
    for note, identifiers, clinical_phrases in cases:
        ops, _ = clinical.split(note)
        masked, _ = redact.mask(ops)
        for value, kind in identifiers.items():
            row = classes.setdefault(kind, [0, 0])
            row[1] += 1
            if value in masked:
                misses.append({"kind": kind, "value": value})
            else:
                row[0] += 1
        for p in clinical_phrases:
            phrases += 1
            if p.lower() in masked.lower():
                leaks.append(p)
    return {"notes": len(cases), "classes": {k: {"caught": c, "total": t} for k, (c, t) in sorted(classes.items())}, "misses": misses, "clinical_phrases": phrases, "clinical_leaks": leaks}


def report() -> dict:
    core, hard = score(evalset.CORE), score(evalset.HARD)
    failures = [f"{k} recall {v['caught']}/{v['total']}" for k, v in core["classes"].items() if v["caught"] / v["total"] < THRESHOLDS[k]]
    failures += [f"clinical leak: {p}" for p in core["clinical_leaks"]]
    return {"core": core, "hard": hard, "gate": "fail" if failures else "pass", "failures": failures}


def main() -> int:
    r = report()
    for name in ("core", "hard"):
        s = r[name]
        print(f"{name}: {s['notes']} notes, clinical leaks {len(s['clinical_leaks'])}/{s['clinical_phrases']}")
        for k, v in s["classes"].items():
            print(f"  {k:10} {v['caught']}/{v['total']}")
    print("gate:", r["gate"], r["failures"] or "")
    return 0 if r["gate"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
