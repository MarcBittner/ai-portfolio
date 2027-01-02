"""Run the test bundles through the same checks and the same counting as the page, against the hand-written dates.

    python -m duedates.score [work|held]
"""

import json
import sys

from . import readings
from .matter import SAMPLE, work_out


def bundles(which: str | None = None) -> list[dict]:
    found = [json.loads(p.read_text()) for p in sorted((readings.DATA / "bundles").glob("*.json"))]
    return [b for b in found if which in (None, b["set"])]


def score(which: str | None = None) -> dict:
    total = {"bundles": 0, "dates": 0, "ai_wrong": 0, "settled_wrong": 0, "held_back": 0, "other": 0, "misses": []}
    for bundle in bundles(which):
        ids = [p["id"] for p in bundle["papers"]]
        got = work_out(bundle["papers"], [(ids, readings.recorded(bundle["id"]))], bundle["court"], SAMPLE["case"])
        lines = {row["event"]: row for row in got["lines"]}
        total["bundles"] += 1
        total["dates"] += len(bundle["answers"])

        def miss(kind, event, what, bundle=bundle):
            total[kind] += 1
            total["misses"].append(f"{bundle['id']} {event}: {what}")

        for want in bundle["answers"]:
            event = want["event"]
            row = lines.pop(event, None)
            if row is None:
                miss("held_back" if want["status"] == "settled" else "other", event, "no line at all")
                continue
            if want["status"] == "settled":
                if row["ai_date"] and row["ai_date"] != want["day"]:
                    miss("ai_wrong", event, f"the AI's own date {row['ai_date']}, right {want['day']}")
                if row["status"] == "lawyer":
                    miss("held_back", event, f"held back: {row['reason']}")
                elif row["day"] != want["day"]:
                    miss("settled_wrong", event, f"settled {row['day']}, right {want['day']}")
            elif row["status"] == "settled":
                miss("settled_wrong", event, f"settled {row['day']} where a lawyer must decide")
            elif row["days"] != want["days"]:
                miss("other", event, f"offered {row['days']}, answers say {want['days']}")
        for event, row in lines.items():
            miss("settled_wrong" if row["status"] == "settled" else "other", event, "a line nobody expected")
    return total


if __name__ == "__main__":
    print(json.dumps(score(sys.argv[1] if len(sys.argv) > 1 else None), indent=1))
