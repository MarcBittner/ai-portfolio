"""Invented startups: every company and number here is made up."""


def _cycles(n: int, base: int, slow: int, slow_ms: int) -> list[int]:
    return [slow_ms + i % 9 if i % (n // slow) == 0 and i // (n // slow) < slow else base + i % 11 for i in range(n)]


SAMPLES = [
    {"id": "packaged", "label": "Polished deck", "name": "Bramblegrip (invented)",
     "success": {"claimed_pct": 99, "successes": 198, "trials": 200, "left_out": 14},
     "unseen": {"claimed_pct": 95, "seen_successes": 940, "seen_trials": 960, "new_successes": 31, "new_trials": 40},
     "latency": {"budget_ms": 30, "samples_ms": _cycles(500, 17, 30, 85)},
     "autonomy": {"claimed_per_hour": 0.1, "hours": 12, "interventions": 1}},
    {"id": "solid", "label": "Plain but solid", "name": "Ferrowind Robotics (invented)",
     "success": {"claimed_pct": 92, "successes": 1912, "trials": 2000, "left_out": 0},
     "unseen": {"claimed_pct": 85, "seen_successes": 1440, "seen_trials": 1500, "new_successes": 366, "new_trials": 400},
     "latency": {"budget_ms": 50, "samples_ms": _cycles(2000, 29, 6, 70)},
     "autonomy": {"claimed_per_hour": 0.5, "hours": 160, "interventions": 41}},
]
