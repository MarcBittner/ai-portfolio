"""Writes the 160 made-up past trends. Each one's later course is fixed here, before any rule."""

import csv
import datetime as dt
import math
import random
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
WEEKS = 72
KINDS = [("sold", 45), ("faded", 65), ("seasonal", 25), ("pushed", 25)]


def curve(w, onset, rise, half_life):
    """0..1: nothing before onset, a smooth climb, then halving every half_life weeks."""
    if w < onset:
        return 0.0
    age = w - onset
    if age <= rise:
        return (1 - math.cos(math.pi * (age + 1) / (rise + 1))) / 2
    return 0.5 ** ((age - rise) / half_life)


def noisy(rng, x, sigma):
    return x * math.exp(rng.gauss(0, sigma))


def one(rng, kind, start):
    onset = rng.randint(16, 24)
    peak = rng.uniform(70, 320)
    quiet = rng.uniform(4, 30)
    ly = [noisy(rng, quiet, 0.18) for _ in range(WEEKS)]
    if kind == "sold":
        rise, half = rng.randint(6, 18), rng.uniform(9, 45)
        s_str, s_lag = rng.uniform(0.5, 1.6), rng.randint(0, 3)
        u_str, u_lag = rng.uniform(0.35, 1.5), rng.randint(2, 9)
        u_half = half * rng.uniform(1.0, 1.6)
    elif kind == "faded":
        rise, half = rng.randint(3, 11), rng.uniform(2, 9)
        s_str, s_lag = rng.uniform(0.0, 1.1), rng.randint(0, 2)
        u_str, u_lag = rng.choice([0, 0, rng.uniform(0.05, 0.6)]), rng.randint(2, 7)
        u_half = half
    elif kind == "seasonal":
        rise, half = rng.randint(4, 9), rng.uniform(3, 7)
        s_str, s_lag = rng.uniform(0.5, 1.4), rng.randint(0, 2)
        u_str, u_lag = rng.uniform(0.3, 1.2), rng.randint(0, 3)
        u_half = half
        again = rng.uniform(0.75, 1.3)
        ly = [noisy(rng, quiet + again * peak * curve(w, onset, rise, half), 0.18)
              for w in range(WEEKS)]
    else:
        rise, half = rng.randint(1, 3), rng.uniform(1.5, 5)
        s_str, s_lag = rng.uniform(0.0, 0.5), rng.randint(0, 2)
        u_str, u_lag = rng.choice([0, 0, rng.uniform(0.02, 0.25)]), rng.randint(1, 5)
        u_half = half
    word = rng.uniform(18, 30)
    search_peak = s_str * word * rng.uniform(0.8, 2.2)
    search_base = rng.choice([0.2, 1.0, 3.0, 6.0])
    usual = rng.uniform(3, 9)
    stores = rng.randint(40, 140)
    site0 = rng.uniform(900_000, 1_100_000)
    drift = rng.uniform(-0.002, 0.006)
    rows = []
    for w in range(WEEKS):
        week = start + dt.timedelta(weeks=w)
        site = site0 * (1 + drift) ** w
        people = noisy(rng, quiet + peak * curve(w, onset, rise, half), 0.2)
        search = noisy(rng, search_base + search_peak * curve(w, onset + s_lag, rise, half), 0.2)
        units = noisy(rng, usual * (1 + u_str * curve(w, onset + u_lag, rise, u_half)), 0.11)
        rows.append({
            "week": week.isoformat(),
            "posts_arrived": (week + dt.timedelta(days=7)).isoformat(),
            "people": round(people * site / site0),
            "site_total": round(site),
            "people_last_year": round(ly[w]),
            "site_total_last_year": round(site0 * (1 + drift) ** (w - 52)),
            # Both figures come from one request, so only their ratio means anything.
            "search_trend": 0 if search < 1 else min(100, round(search)),
            "search_word": round(noisy(rng, word, 0.05)),
            "units_per_store": round(units, 2),
            "stores": stores,
            "sales_arrived": (week + dt.timedelta(days=16)).isoformat(),
        })
    return rows


def main():
    rng = random.Random(20270104)
    kinds = [k for k, n in KINDS for _ in range(n)]
    rng.shuffle(kinds)
    split = {}
    for kind, n in KINDS:
        ids = [i for i, k in enumerate(kinds) if k == kind]
        rng.shuffle(ids)
        # Odd groups alternate which half gets the spare one.
        cut = n // 2 + (1 if kind in ("sold", "seasonal") else 0)
        for j, i in enumerate(ids):
            split[i] = "set" if j < cut else "count"
    # 45 + 65 + 25 + 25 splits into 80 and 80.
    trends, weekly = [], []
    for i, kind in enumerate(kinds):
        tid = f"P{i + 1:03d}"
        start = dt.date(2021, 1, 4) + dt.timedelta(weeks=rng.randint(0, 150))
        trends.append({"past_trend": tid, "later_course": kind, "half": split[i]})
        weekly += [{"past_trend": tid, **r} for r in one(rng, kind, start)]
    DATA.mkdir(exist_ok=True)
    for name, rows in (("past_trends.csv", trends), ("past_weekly.csv", weekly)):
        with open(DATA / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    print(sum(t["half"] == "set" for t in trends), "set,",
          sum(t["half"] == "count" for t in trends), "count")


if __name__ == "__main__":
    main()
