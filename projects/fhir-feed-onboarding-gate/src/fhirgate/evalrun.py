"""Mapping accuracy per field class on labelled feeds, plus the release gate. `python -m fhirgate.evalrun`."""

from __future__ import annotations

from .feeds import EVAL_FEEDS
from .isolation import suite
from .mapping import parse_csv, propose

CLASSES = {"member": "Patient.", "claim": "Claim."}
MIN_ACCURACY = 0.85


def evaluate(visitor: str = "eval", use_model: bool = False, flaws: frozenset[str] = frozenset()) -> dict:
    rows, tiers, wrong_total = [], set(), 0
    for name, text, truth in EVAL_FEEDS:
        cols, _ = parse_csv(text)
        got = propose(text, visitor, use_model)
        if got["label"] and not got["model_note"]:
            tiers.add(": ".join(x for x in (got["tier"], got["label"]) if x))
        pred = {c["column"]: c["field"] for c in got["columns"]}
        row = {"feed": name}
        for cls, prefix in CLASSES.items():
            want = [(c, f) for c, f in zip(cols, truth, strict=True) if f.startswith(prefix)]
            row[cls] = f"{sum(pred[c] == f for c, f in want)}/{len(want)}"
        row["correct"] = sum(pred[c] == f for c, f in zip(cols, truth, strict=True))
        row["wrong"] = sum(pred[c] not in (None, f) for c, f in zip(cols, truth, strict=True))
        row["unmapped"] = sum(pred[c] is None for c in cols)
        row["columns"] = len(cols)
        wrong_total += row["wrong"]
        rows.append(row)
    accuracy = sum(r["correct"] for r in rows) / sum(r["columns"] for r in rows)
    iso = suite(flaws)
    reasons = []
    if iso["blocked"] != iso["total"]:
        reasons.append(f"{iso['total'] - iso['blocked']} isolation attack(s) leaked data")
    if accuracy < MIN_ACCURACY:
        reasons.append(f"mapping accuracy {accuracy:.0%} is under {MIN_ACCURACY:.0%}; unmapped columns need a person")
    return {"feeds": rows, "accuracy": round(accuracy, 3), "wrong": wrong_total, "isolation": iso,
            "gate": "BLOCKED" if reasons else "PASS", "reasons": reasons, "model": sorted(tiers),
            "mode": "model + checks" if tiers else "checks only"}


if __name__ == "__main__":
    import json

    print(json.dumps(evaluate(), indent=2))
