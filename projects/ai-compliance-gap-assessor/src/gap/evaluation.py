import json
from pathlib import Path

from gap.engine import load, trigger

BASELINE = Path(__file__).parent / "data" / "eval_baseline.json"
TOLERANCE = 0.02


def _prf(rows: list[dict]) -> dict:
    tp = sum(len(set(r["got"]) & set(r["expected"])) for r in rows)
    fp = sum(len(set(r["got"]) - set(r["expected"])) for r in rows)
    fn = sum(len(set(r["expected"]) - set(r["got"])) for r in rows)
    empty = [r for r in rows if not r["expected"]]
    return {"n": len(rows), "recall": round(tp / (tp + fn), 3) if tp + fn else None,
            "precision": round(tp / (tp + fp), 3) if tp + fp else None,
            "unrelated_changes": len(empty), "unrelated_clean": sum(1 for r in empty if not r["got"])}


def evaluate() -> dict:
    rows = []
    for item in load("eval_set.json"):
        got = [t["control"] for t in trigger(item["text"])]
        rows.append({**item, "got": got, "missed": sorted(set(item["expected"]) - set(got)),
                     "extra": sorted(set(got) - set(item["expected"]))})
    by = {s: _prf([r for r in rows if r["split"] == s]) for s in ("dev", "holdout")}
    overall = _prf(rows)
    base = json.loads(BASELINE.read_text()) if BASELINE.exists() else None
    checks = [
        {"name": "holdout recall at least 0.80", "pass": (by["holdout"]["recall"] or 0) >= 0.80},
        {"name": "every unrelated change triggers nothing", "pass": overall["unrelated_clean"] == overall["unrelated_changes"]},
    ]
    if base:
        for k in ("recall", "precision"):
            checks.append({"name": f"holdout {k} within {TOLERANCE} of baseline {base['holdout'][k]}",
                           "pass": (by["holdout"][k] or 0) >= base["holdout"][k] - TOLERANCE})
    return {"n": len(rows), "overall": overall, "by_split": by, "rows": rows,
            "gate": {"pass": all(c["pass"] for c in checks), "checks": checks}}


if __name__ == "__main__":
    e = evaluate()
    print(json.dumps({"overall": e["overall"], "by_split": e["by_split"]}, indent=1))
    for r in e["rows"]:
        print(r["id"], r["split"], "missed", r["missed"], "extra", r["extra"])
    for c in e["gate"]["checks"]:
        print("PASS" if c["pass"] else "FAIL", c["name"])
    raise SystemExit(0 if e["gate"]["pass"] else 1)
