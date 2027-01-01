"""Writes the made-up weekly rows and suggestion logs of the twelve pilots: python -m paidoff.make_data

The verdicts are not written here. This draws weeks and logs; the other modules find what they show.
"""

import csv
from pathlib import Path

import numpy as np

SEED = 4127
DATA = Path(__file__).parent / "data"

# base, true gain, spread between sites, spread of a week, gain everyone gets (all as shares of base),
# extra gain per week at the pilot sites before the pilot, log size, share followed, share already planned
PILOTS = {
    "forecast": (34.0, 0.14, 0.012, 0.03, 0.01, 0.0, 1140, 0.0, 0.0),
    "visits": (64.0, 0.008, 0.012, 0.04, 0.09, 0.0, 960, 0.64, 0.55),
    "tender": (38.0, 0.46, 0.14, 0.12, 0.01, 0.0, 240, 0.70, 0.20),
    "orders": (11.5, 0.45, 0.02, 0.04, 0.02, 0.0, 2400, 0.88, 0.10),
    "repair": (26.0, 0.20, 0.03, 0.05, 0.01, 0.012, 880, 0.62, 0.30),
    "calls": (14.0, 0.43, 0.03, 0.05, 0.0, 0.0, 1500, 0.81, 0.05),
    "complaints": (3.1, 0.31, 0.13, 0.08, 0.02, 0.0, 720, 0.74, 0.35),
    "manuals": (48.0, 0.34, 0.03, 0.05, 0.0, 0.0, 520, 0.90, 0.02),
    "invoices": (6.0, 0.40, 0.025, 0.06, 0.01, 0.0, 1800, 0.66, 0.15),
    "scrap": (41.0, 0.19, 0.035, 0.07, 0.02, 0.0, 310, 0.60, 0.25),
    "records": (34.0, 0.33, 0.04, 0.06, 0.0, 0.0, 430, 0.72, 0.10),
    "training": (41.0, 0.03, 0.06, 0.08, 0.01, 0.0, 200, 0.68, 0.30),
}
CHANGED_PLANS = 9  # of the forecast's suggestions


def weeks_of(rng, base, gain, site_sd, week_sd, trend, drift):
    level = base * rng.normal(1.0, 0.05, (12, 1))
    rows = level + base * rng.normal(0.0, week_sd, (12, 24))
    after = trend + rng.normal(0.0, site_sd, 12)
    after[:4] += gain
    # Every measure here is better when lower.
    rows[:, 12:] -= base * after[:, None]
    rows[:4] -= base * drift * np.minimum(np.arange(24), 12)
    return np.round(rows, 2)


def log_of(rng, n, followed, already):
    own = rng.integers(20, 400, n)
    suggestion = np.where(rng.random(n) < already, own, own + rng.choice([-1, 1], n) * rng.integers(1, 15, n))
    went_out = np.where((rng.random(n) < followed) | (suggestion == own), suggestion, own)
    return suggestion, own, went_out


def forecast_log(rng, n):
    own = rng.integers(20, 400, n)
    suggestion = own + rng.choice([-1, 1], n) * rng.integers(1, 15, n)
    went_out = own.copy()
    taken = rng.choice(n, CHANGED_PLANS, replace=False)
    went_out[taken] = suggestion[taken]
    return suggestion, own, went_out


def main() -> None:
    rng = np.random.default_rng(SEED)
    with open(DATA / "weeks.csv", "w", newline="") as weeks, open(DATA / "log.csv", "w", newline="") as log:
        w, lw = csv.writer(weeks, lineterminator="\n"), csv.writer(log, lineterminator="\n")
        w.writerow(["idea", "site", "group", "week", "period", "value"])
        lw.writerow(["idea", "case", "site", "week", "suggested", "own_plan", "went_out"])
        for idea, (base, gain, site_sd, week_sd, trend, drift, n, followed, already) in PILOTS.items():
            rows = weeks_of(rng, base, gain, site_sd, week_sd, trend, drift)
            for s in range(12):
                for k in range(24):
                    w.writerow([idea, f"site {s + 1}", "with" if s < 4 else "without", k + 1,
                                "before" if k < 12 else "with pilot", f"{rows[s, k]:.2f}"])
            suggestion, own, out = (
                forecast_log(rng, n) if idea == "forecast" else log_of(rng, n, followed, already)
            )
            for i in range(n):
                lw.writerow([idea, i + 1, f"site {i % 4 + 1}", 13 + i * 12 // n, suggestion[i], own[i], out[i]])


if __name__ == "__main__":
    main()
