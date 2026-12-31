"""Right, wrong, rightly not answered, wrongly not answered, and how well the boxes fit, over the test questions."""
from doorproof import prompt
from doorproof.check import ENOUGH_OVERLAP, check


def outcome(gold: str, got: str) -> str:
    if got == "cannot_tell":
        return "rightly_not_answered" if gold == "cannot_tell" else "wrongly_not_answered"
    return "right" if got == gold else "wrong"


def score(tests: list[dict], recorded: dict) -> dict:
    totals = dict.fromkeys(("right", "wrong", "rightly_not_answered", "wrongly_not_answered"), 0)
    rows, overlaps, struck = [], [], 0
    for item in tests:
        checked = check(recorded[prompt.key(item["text"], item["evidence"])], item["text"], item["evidence"])
        result = outcome(item["gold"], checked["verdict"])
        totals[result] += 1
        struck += checked["struck"]
        overlaps += [p["iou"] for s in checked["statements"] for p in s["proofs"]]
        rows.append({"question": item["text"], "expected": item["gold"], "got": checked["verdict"], "outcome": result,
                     "given": [prompt.SOURCES[s]["title"] for s in item["evidence"]]})
    return {**totals, "questions": len(tests),
            "without_evidence": sum(t["gold"] == "cannot_tell" for t in tests),
            "boxes": len(overlaps), "boxes_over_half": sum(o >= ENOUGH_OVERLAP for o in overlaps),
            "mean_overlap": round(sum(overlaps) / len(overlaps), 2) if overlaps else 0.0,
            "statements_struck": struck, "rows": rows}
