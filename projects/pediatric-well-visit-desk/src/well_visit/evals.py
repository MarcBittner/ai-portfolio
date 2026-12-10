from __future__ import annotations

from . import rules
from .data import CHARTS


def report() -> list[dict]:
    totals = {k: [0, 0, 0] for k in ("vaccines due", "vaccines overdue", "screenings due", "growth flags")}
    for chart in CHARTS:
        facts, want = rules.prepare(chart), chart["expect"]
        got = {
            "vaccines due": {v["vaccine"] for v in facts["vaccines"] if v["status"] == "due"},
            "vaccines overdue": {v["vaccine"] for v in facts["vaccines"] if v["status"] == "overdue"},
            "screenings due": set(facts["screenings"]),
            "growth flags": {"flag"} if facts["growth"] else set(),
        }
        expected = {
            "vaccines due": set(want["due"]),
            "vaccines overdue": set(want["overdue"]),
            "screenings due": set(want["screenings"]),
            "growth flags": {"flag"} if want["growth"] else set(),
        }
        for key, row in totals.items():
            row[0] += len(got[key] & expected[key])
            row[1] += len(expected[key] - got[key])
            row[2] += len(got[key] - expected[key])
    return [{"check": k, "found": a, "missed": b, "extra": c} for k, (a, b, c) in totals.items()]


def passed() -> bool:
    return all(r["missed"] == 0 and r["extra"] == 0 for r in report())
