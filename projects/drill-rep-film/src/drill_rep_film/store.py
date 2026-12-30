import threading
from collections import OrderedDict

from .core import DRILLS, check_reps, summarize

MAX_DESKS = 500
MAX_SESSIONS = 30

SAMPLE_HISTORY = [
    ("serve-receive", "sample-1", "Sample athlete A", "2026-12-21", [2, 1, 2, 0, 1, 2], ["early", "early", "", "feet", "early", ""]),
    ("serve-receive", "sample-2", "Sample athlete B", "2026-12-22", [3, 2, 3, 2, 2, 3], ["", "low", "", "angle", "low", ""]),
    ("form-shooting", "sample-3", "Sample athlete C", "2026-12-23", [1, 0, 1, 1, 0, 0], ["", "elbow", "", "", "elbow", "follow"]),
]


class Conflict(ValueError):
    pass


def _sample(row) -> dict:
    drill_id, sid, athlete, day, points, missed = row
    reps = [{"t": 2.0 + 4 * i, "points": p, "missed": [m] if m else []} for i, (p, m) in enumerate(zip(points, missed, strict=True))]
    body = {"id": sid, "drill": drill_id, "athlete": athlete, "duration": 4.0 * len(reps), "reps": reps}
    return {**body, "day": day, "sample": True, "summary": summarize(DRILLS[drill_id], reps)}


class Store:
    """Sessions per browser key, in memory: one visitor never sees another's."""

    def __init__(self):
        self._lock = threading.Lock()
        self._desks: OrderedDict[str, dict[str, dict]] = OrderedDict()

    def add(self, desk: str, body: dict, day: str) -> tuple[dict, bool]:
        drill = check_reps(body["drill"], body["duration"], body["reps"])
        with self._lock:
            sessions = self._desks.setdefault(desk, {})
            self._desks.move_to_end(desk)
            while len(self._desks) > MAX_DESKS:
                self._desks.popitem(last=False)
            old = sessions.get(body["id"])
            if old is not None:
                if any(old[k] != body[k] for k in body):
                    raise Conflict("this session id already holds different reps")
                return old, True
            before = [s for s in sessions.values() if s["drill"] == body["drill"] and s["athlete"] == body["athlete"]]
            previous = before[-1]["summary"]["pct"] if before else None
            row = {**body, "day": day, "sample": False, "summary": summarize(drill, body["reps"], previous)}
            sessions[body["id"]] = row
            while len(sessions) > MAX_SESSIONS:
                del sessions[next(iter(sessions))]
            return row, False

    def list(self, desk: str) -> list[dict]:
        with self._lock:
            mine = list(self._desks.get(desk, {}).values())
        return mine[::-1] + [_sample(r) for r in SAMPLE_HISTORY]
