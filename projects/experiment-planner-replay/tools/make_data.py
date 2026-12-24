"""Writes the four invented campaigns. The app only reads the files, it does not know these formulas."""
import csv
import json
import sys
from pathlib import Path

import numpy as np

OUT = Path(__file__).parent.parent / "src/replay/data"


def bump(x, mid, width):
    return np.exp(-0.5 * ((x - mid) / (0.6 * width)) ** 2)


def absorber(s):
    c, m, cs, add = s
    dose = (c - 118) / 22 + (m - 14) / 11
    eff = 22 + 6.6 * np.exp(-0.5 * dose**2) * (0.55 + 0.45 * bump(c, 112, 13)) * (0.6 + 0.4 * bump(cs, 19, 6)) * (0.7 + 0.3 * bump(add, 1.5, 0.7))
    return eff, 70 + 26 * bump(cs, 23, 9) - 5 * max(0, add - 2) - 0.12 * max(0, c - 125)


def contact(s):
    mm, soak, rinse, dry = s
    eff = 23 + 5.8 * bump(np.log(mm), np.log(1.0), 0.55) * (0.6 + 0.4 * bump(soak, 40, 16)) * (0.75 + 0.25 * bump(rinse, 2, 0.9)) * (0.75 + 0.25 * bump(dry, 100, 18))
    return eff, 84 + 9 * bump(soak, 45, 20) + 3 * bump(dry, 105, 20)


def buffer(s):
    t, cycles, pulse, purge = s
    eff = 22.5 + 6.2 * bump(t, 92, 9) * (0.55 + 0.45 * bump(cycles, 150, 35)) * (0.75 + 0.25 * bump(purge, 14, 5)) * (0.85 + 0.15 * bump(pulse, 250, 110))
    return eff, 78 + 16 * bump(cycles, 175, 50) - 0.25 * max(0, t - 105)


def front(s):
    watts, oxygen, pressure, nm = s
    eff = 23 + 5.6 * bump(watts, 70, 22) * (0.5 + 0.5 * bump(oxygen, 1.4, 0.55)) * (0.75 + 0.25 * bump(pressure, 4, 1.6)) * (0.7 + 0.3 * bump(nm, 95, 18))
    return eff, 90 + 5 * bump(watts, 60, 30) - 1.5 * abs(oxygen - 1.5)


CAMPAIGNS = json.loads((OUT / "campaigns.json").read_text(encoding="utf-8"))
SPACE = {
    "absorber": (absorber, [np.arange(90, 151, 5), np.arange(5, 31, 5), np.arange(5, 31, 2.5), np.arange(0, 3.1, 0.5)], (135, 10, 10, 0.5), 11),
    "contact": (contact, [[0.2, 0.3, 0.5, 0.7, 1, 1.5, 2, 3], np.arange(5, 61, 5), np.arange(0, 5), np.arange(60, 131, 10)], (0.3, 15, 1, 80), 13),
    "buffer": (buffer, [np.arange(70, 126, 5), np.arange(80, 241, 20), np.arange(50, 501, 50), np.arange(5, 31, 5)], (115, 100, 150, 10), 19),
    "front": (front, [np.arange(30, 121, 10), np.arange(0, 3.1, 0.25), np.arange(2, 8.1, 1), np.arange(60, 141, 10)], (100, 0.5, 3, 110), 3),
}


def make(name, seed=None):
    formula, grid, usual, own_seed = SPACE[name]
    seed = own_seed if seed is None else seed
    rng = np.random.default_rng(seed)
    grid = [np.asarray(g, float) for g in grid]
    at = lambda idx: tuple(float(g[i]) for g, i in zip(grid, idx))
    centre = [int(np.argmin(abs(g - u))) for g, u in zip(grid, usual)]
    runs, seen, best = [], set(), (-1.0, centre)
    for week in range(1, 17):
        week_runs = []
        while len(week_runs) < 6:
            base = best[1] if week > 1 else centre
            idx = list(base)
            # A team changes one or two settings at a time, and looks at one of them for a week.
            for k in {(week - 1) % 4, int(rng.integers(4))} if rng.random() < 0.75 else {int(rng.integers(4))}:
                idx[k] = int(np.clip(idx[k] + rng.integers(-2, 3), 0, len(grid[k]) - 1))
            if rng.random() < 0.45:
                idx = [int(rng.integers(len(g))) for g in grid]
            if tuple(idx) in seen:
                continue
            seen.add(tuple(idx))
            eff, kept = formula(at(idx))
            eff, kept = eff + rng.normal(0, 0.22), kept + rng.normal(0, 1.0)
            failed = rng.random() < 0.05 and week > 1
            week_runs.append((idx, None if failed else round(eff, 2), None if failed else round(min(kept, 99.5), 1)))
        for idx, eff, kept in week_runs:
            runs.append((len(runs) + 1, week, *(f"{v:g}" for v in at(idx)), "" if eff is None else eff, "" if kept is None else kept))
            if eff is not None and kept >= 88 and eff > best[0]:
                best = (eff, idx)
    meta = next(c for c in CAMPAIGNS if c["id"] == name)
    with (OUT / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["run", "week", *meta["names"], "result", "kept"])
        w.writerows((f"T{r[0]:02d}", *r[1:]) for r in runs)


if __name__ == "__main__":
    for n in sys.argv[1:] or SPACE:
        make(n)
