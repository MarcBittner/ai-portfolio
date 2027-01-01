"""The way back, tried at every quarter hour of the recorded day, each from a fresh start.

`python -m buttonmove.turns` works out all turns and the checker's figures and saves them with
the check sum of the day they were made from.
"""
import hashlib
import json
import sys
from pathlib import Path

from . import check
from .data import CASES, recorded_day
from .door import play
from .report import compare, way_back

STEP = 900
PATH = Path(__file__).with_name("turns.json")


def input_sha256() -> str:
    day = json.dumps(recorded_day(), sort_keys=True).encode()
    return hashlib.sha256(day + CASES.read_bytes()).hexdigest()


def moments() -> list[int]:
    day = recorded_day()
    return list(range(day["start"], day["end"], STEP))


def turn(choice: int, at: int) -> dict:
    back = way_back(play(recorded_day(), {"mode": choice}, turn=at))
    return {"at": at, "left_alone": len(back["left"]), "twice": len(back["twice"]),
            "late": len(back["late"]),
            "late_by": max((times[0] - o.opened for o, times in back["late"]), default=0), "extra_calls": len(back["extra_calls"])}


def worst(rows: list[dict]) -> int:
    return max(range(len(rows)), key=lambda i: (rows[i]["left_alone"], rows[i]["late"], rows[i]["late_by"], rows[i]["twice"], -i))


def calls_for_nothing(settings: dict) -> int:
    return len(compare(play(recorded_day(), settings))["extra"])


def build(path: Path = PATH) -> dict:
    extra = {str(c): calls_for_nothing({"mode": c}) for c in (1, 2, 3)}
    extra["3_without_replay"] = calls_for_nothing({"mode": 3, "no_replay": True})
    saved = {"calls_for_nothing": extra,
             "input_sha256": input_sha256(), "figures": check.figures(),
             "turns": {str(c): [turn(c, t) for t in moments()] for c in (1, 2, 3)}}
    path.write_text(json.dumps(saved))
    return saved


def load(path: Path = PATH) -> dict:
    """The saved turns if they were made from today's input, else made now."""
    try:
        saved = json.loads(path.read_text())
        if saved["input_sha256"] == input_sha256():
            return saved
    except (OSError, ValueError, KeyError):
        pass
    try:
        return build(path)
    except OSError:
        return build(Path("/tmp/turns.json"))


if __name__ == "__main__":
    s = build()
    print(s["figures"], file=sys.stderr)
    for c, rows in s["turns"].items():
        w = rows[worst(rows)]
        print(c, "moments", len(rows), "left", sum(r["left_alone"] for r in rows),
              "moments with twice", sum(bool(r["twice"]) for r in rows), "worst", w, file=sys.stderr)
