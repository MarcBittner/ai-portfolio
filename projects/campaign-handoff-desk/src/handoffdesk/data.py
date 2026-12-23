"""Invented work-management export for a pharma media agency. Seeded, so every run is identical."""

import random
from datetime import date, timedelta

STAGES = [
    ("Brief", "Strategy"),
    ("Audience setup", "Data"),
    ("Data exchange", "Data"),
    ("MLR review", "Medical, legal, regulatory"),
    ("Trafficking", "Media"),
    ("Launch QA", "Media"),
    ("Measurement", "Analytics"),
]

# stage: (wait days, work days, hours, chance of being sent back, done by hand)
PROFILE = {
    "Brief": (1, 2, 6, 0.10, False),
    "Audience setup": (2, 2, 8, 0.15, True),
    "Data exchange": (4, 2, 5, 0.20, True),
    "MLR review": (5, 3, 4, 0.55, False),
    "Trafficking": (2, 1, 7, 0.20, True),
    "Launch QA": (1, 1, 3, 0.10, True),
    "Measurement": (2, 3, 6, 0.05, True),
}

CHECKS = {
    "isi": ("Important safety information attached", "Missing safety information"),
    "balance": ("Benefit and risk shown with equal weight", "Benefit and risk not balanced"),
    "references": ("Every claim tied to an annotated reference", "Claim without a reference"),
    "job_code": ("Job code and expiry date on the piece", "Missing job code or expiry date"),
    "final_copy": ("Final copy, not a draft", "Draft copy submitted"),
    "suppression": ("Audience suppression list attached", "No suppression list"),
}
OTHER_REASONS = ["Reviewer wants a claim reworded", "Client changed the offer"]

HEADER = ["task_id", "campaign", "stage", "team", "ready", "started", "finished", "hours", "by_hand", "sent_back_for"]


def history(seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    reasons = [c[1] for c in CHECKS.values()]
    rows = []
    for n in range(1, 25):
        ready = date(2026, 8, 3) + timedelta(days=rng.randrange(0, 75))
        for stage, team in STAGES:
            wait, work, hours, back, by_hand = PROFILE[stage]
            started = ready + timedelta(days=max(0, wait + rng.randint(-1, 2)))
            finished = started + timedelta(days=max(1, work + rng.randint(-1, 1)))
            reason = ""
            if rng.random() < back:
                reason = rng.choice(reasons if rng.random() < 0.8 else OTHER_REASONS)
                finished += timedelta(days=rng.randint(3, 6))
            rows.append(dict(zip(HEADER, [
                f"T-{len(rows) + 1:03d}", f"Campaign {n:02d}", stage, team, ready.isoformat(), started.isoformat(),
                finished.isoformat(), hours + rng.randint(-1, 2), "yes" if by_hand else "no", reason,
            ])))
            ready = finished
    return rows


PEOPLE = [
    ("Data analyst 1", ["Audience setup", "Data exchange"], 30),
    ("Data analyst 2", ["Audience setup", "Data exchange", "Measurement"], 30),
    ("Trafficker 1", ["Trafficking", "Launch QA"], 32),
    ("Trafficker 2", ["Trafficking", "Launch QA"], 32),
    ("Analytics lead", ["Measurement"], 24),
    ("Project manager", ["Brief", "Launch QA"], 28),
]

# (task, campaign, stage, hours, assigned to)
NEXT_WEEK = [
    ("Build physician audience", "Campaign 25", "Audience setup", 12, "Data analyst 1"),
    ("Match partner data file", "Campaign 26", "Data exchange", 14, "Data analyst 1"),
    ("Refresh suppression list", "Campaign 27", "Audience setup", 9, "Data analyst 1"),
    ("Send partner data file", "Campaign 25", "Data exchange", 8, "Data analyst 1"),
    ("Build caregiver audience", "Campaign 28", "Audience setup", 10, "Data analyst 2"),
    ("Traffic display flight", "Campaign 22", "Trafficking", 18, "Trafficker 1"),
    ("Traffic email wave 2", "Campaign 23", "Trafficking", 12, "Trafficker 1"),
    ("QA tracking pixels", "Campaign 22", "Launch QA", 8, "Trafficker 1"),
    ("Traffic paid social", "Campaign 24", "Trafficking", 9, "Trafficker 2"),
    ("Mid-flight report", "Campaign 19", "Measurement", 14, "Analytics lead"),
    ("Script lift readout", "Campaign 17", "Measurement", 13, "Analytics lead"),
    ("Kickoff briefs", "Campaign 29", "Brief", 10, "Project manager"),
]


def _sub(key, campaign, piece, missing):
    return {"id": key, "campaign": campaign, "piece": piece, "checks": {c: c not in missing for c in CHECKS},
            "sent": False}


def submissions() -> list[dict]:
    return [
        _sub("S-1", "Campaign 25", "Physician email, wave 1", ["references", "job_code"]),
        _sub("S-2", "Campaign 26", "Patient display banner", ["isi", "balance"]),
        _sub("S-3", "Campaign 27", "Caregiver social post", ["suppression"]),
        _sub("S-4", "Campaign 28", "Physician portal page", []),
    ]
