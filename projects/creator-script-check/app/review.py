"""What happens to the recorded answers when the AI may decide alone from a given sureness upwards."""
import json
from pathlib import Path

DATA = Path(__file__).parent / "data"
NEVER = 101
MINUTES = 3


def load(name):
    return json.loads((DATA / name).read_text())


def rows(scripts="scripts.json", answers="answers.json"):
    return [{**s, "ai": a} for s, a in zip(load(scripts), load(answers)["answers"], strict=True)]


def counts(rows_, sure):
    alone = [r for r in rows_ if r["ai"]["sure"] >= sure]
    slipped = [r["n"] for r in alone if r["label"]["verdict"] == "stop" and r["ai"]["verdict"] == "pass"]
    stopped = [r["n"] for r in alone if r["label"]["verdict"] == "pass" and r["ai"]["verdict"] == "stop"]
    return {
        "sure": sure,
        "total": len(rows_),
        "read": len(rows_) - len(alone),
        "slipped": slipped,
        "stopped": stopped,
        "right_alone": len(alone) - len(slipped) - len(stopped),
        "alone": len(alone),
        "hours_saved": round(len(alone) * MINUTES / 60, 2),
        "hours_all": round(len(rows_) * MINUTES / 60, 2),
    }


def first_without_slips(rows_):
    return next(s for s in range(50, NEVER + 1) if not counts(rows_, s)["slipped"])
