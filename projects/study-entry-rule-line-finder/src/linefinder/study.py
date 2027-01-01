"""The made-up study run over the made-up records, and the comparison with the hand labels."""
import json
from functools import lru_cache

from .reader import DATA, key, read_notes
from .rules import DEFAULTS, decide

RECORDS = json.loads((DATA / "records.json").read_text())
LABELS = json.loads((DATA / "labels.json").read_text())


@lru_cache(maxsize=1)
def notes() -> tuple[dict, str]:
    # Recorded answers only: a live reading of every note took over 40 s on the first visit after a start.
    return read_notes(RECORDS, ask=None)


def run(params: dict, answers=()) -> list[dict]:
    readings = notes()[0]
    return [decide(r, readings, answers, params) for r in RECORDS]


def score(results: list[dict]) -> dict:
    got = {r["id"]: r["verdict"] for r in results}
    want = {pid: x["label"] for pid, x in LABELS.items()}
    return {
        "total": len(got),
        "right": sum(got[p] == want[p] for p in got),
        "wrongly_in": [p for p in got if got[p] == "fits" and want[p] != "fits"],
        "wrongly_out": [p for p in got if got[p] == "not_fit" and want[p] != "not_fit"],
        "needless_nurse": [p for p in got if got[p] == "nurse" and want[p] != "nurse"],
        "sent_to_nurse": sum(v == "nurse" for v in got.values()),
    }


def evaluate(changed: dict | None = None, answers=()) -> dict:
    """Moves are counted against the first visit: the starting rules and no nurse answers."""
    start = run(DEFAULTS)
    results = run({**DEFAULTS, **(changed or {})}, answers)
    moved = []
    for before, after in zip(start, results):
        if before["verdict"] != after["verdict"]:
            old = {r["id"]: r for r in before["rules"]}
            because = [r for r in after["rules"] if r["status"] != old[r["id"]]["status"]]
            moved.append({"id": after["id"], "from": before["verdict"], "to": after["verdict"], "because": because})
    return {"results": results, "moved": moved, "score": score(start), "notes_read_by": notes()[1], "facts": facts()}


def facts() -> dict:
    """What was read from each note, by patient and line number, so the page can mark the quoted words."""
    readings = notes()[0]
    return {r["id"]: {x["n"]: readings[key(x["date"], x["text"])] for x in r["lines"] if x["kind"] == "Note"}
            for r in RECORDS}
