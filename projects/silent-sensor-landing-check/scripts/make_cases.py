"""Writes the 96 landings. Run once, before the flight software existed; the output is committed."""

import json
import random
from pathlib import Path

HEIGHTS = [15000, 12000, 10000, 8000, 7000, 6000, 5500, 5000, 4600, 4400, 4200, 4100, 3600, 3000, 2000, 1000]
AWAY_MS = [80, 120, 180, 250, 300, 400, 500, 600, 700, 800, 1000, 1200, 1500, 2000, 2500, 3000]
LATE_MS = [200, 250, 300, 350, 400, 450, 500, 550, 600, 650, 700, 800, 900, 1000, 1100, 1200]
SOFT = "lands at 1.0 m/s or slower"
GOOD = "lands at 1.0 m/s or slower, and the descent is never stopped"


def rows():
    rng = random.Random(20270101)
    away, late = AWAY_MS[:], LATE_MS[:]
    rng.shuffle(away)
    rng.shuffle(late)
    for kind, count in (("silent", 16), ("returns", 16), ("frozen", 16), ("late", 16), ("good", 32)):
        for i in range(count):
            yield {
                "kind": kind,
                "fault_height_mm": 0 if kind == "good" else HEIGHTS[i],
                "fault_ms": away[i] if kind == "returns" else late[i] if kind == "late" else 0,
                "load_g": rng.randrange(0, 5001, 500),
                "gust_seed": rng.randrange(1, 2**31),
                "line_seed": rng.randrange(1, 2**31),
                "right": GOOD if kind == "good" else SOFT,
            }


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "src/silentsensor/static/data/cases.json"
    cases = list(rows())
    shown = next(i for i, c in enumerate(cases) if c["kind"] == "silent" and c["fault_height_mm"] == 4200)
    body = ",\n".join("  " + json.dumps(c) for c in cases)
    out.write_text(f'{{"shown": {shown}, "cases": [\n{body}\n]}}\n')
