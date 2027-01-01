"""Thirty cases with the answer written before the code. The page counts how many still give it."""
import json
from pathlib import Path

from . import papers, rules

CASES = json.loads((Path(__file__).parent / "cases.json").read_text())


def check(case: dict, book: papers.Book | None = None) -> list[str]:
    """The differences between the written answer and what the rules give now."""
    expect = case["expect"]
    try:
        got = rules.run(book or papers.load(), case["request"])
    except rules.RuleError as refusal:
        return [] if expect.get("error", "\0") in str(refusal) else [f"refused: {refusal}"]
    if "error" in expect:
        return [f"expected a refusal naming {expect['error']}"]
    actual = {
        "stops": [s["name"] for s in got["services"]],
        "holds": got["holds"],
        "at": got["at"],
        "also": [a["name"] for a in got["also"]],
        "deadline": got["clock"]["deadline"],
        "status": got["decision"]["status"] if got["decision"] else None,
    }
    if "row" in expect:
        row = next(s for s in got["services"] if s["name"] == expect["row"])
        actual |= {k: row[k] for k in ("plan", "tested", "counted")} | {"row": row["name"]}
    return [f"{k}: {actual[k]!r}, written {v!r}" for k, v in expect.items() if actual[k] != v]


def score() -> dict:
    book = papers.load()
    return {"passed": sum(not check(c, book) for c in CASES), "total": len(CASES)}
