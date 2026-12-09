"""DORA and developer-experience scorecard over a generated, fictional delivery history."""

from __future__ import annotations

import math
import random
from statistics import median

WEEKS = 8
# team, on golden path, deploys/week, lead hours, failure rate, restore hours, DX score, friction -> hours lost per dev per week, developers
TEAMS = [
    ("checkout", True, 11, 5, 0.07, 0.6, 76, {"local-setup": 0.5, "flaky-tests": 1.4, "deploy-wait": 0.3, "finding-logs": 0.4}, 8),
    ("ledger", True, 7, 9, 0.09, 0.9, 71, {"local-setup": 0.6, "flaky-tests": 2.1, "deploy-wait": 0.5, "finding-logs": 0.5}, 6),
    ("search", True, 9, 7, 0.08, 0.8, 74, {"local-setup": 0.4, "flaky-tests": 1.1, "deploy-wait": 0.4, "finding-logs": 0.6}, 5),
    ("billing", False, 2, 52, 0.19, 5.5, 52, {"local-setup": 2.8, "flaky-tests": 1.9, "deploy-wait": 3.1, "finding-logs": 1.7}, 9),
    ("onboarding", False, 3, 31, 0.15, 3.2, 58, {"local-setup": 3.4, "flaky-tests": 1.2, "deploy-wait": 1.8, "finding-logs": 1.1}, 7),
    ("reporting", False, 1, 96, 0.24, 9.0, 47, {"local-setup": 2.2, "flaky-tests": 0.9, "deploy-wait": 3.8, "finding-logs": 2.3}, 4),
]
# friction -> (platform work, share of the lost hours it is expected to remove, engineer-weeks)
INVESTMENTS = {
    "local-setup": ("One-command local environment", 0.7, 4),
    "flaky-tests": ("Quarantine and rerun for flaky tests", 0.6, 3),
    "deploy-wait": ("Move the remaining services to the golden-path pipeline", 0.8, 6),
    "finding-logs": ("Default dashboards and log queries per service", 0.5, 2),
}


def history(seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    events = []
    for team, golden, per_week, lead, fail_rate, restore, *_ in TEAMS:
        count = per_week * WEEKS
        failed = set(rng.sample(range(count), round(count * fail_rate)))
        for i in range(count):
            events.append({"team": team, "golden": golden, "week": i % WEEKS, "lead_hours": round(lead * rng.uniform(0.6, 1.4), 1),
                           "failed": i in failed, "restore_hours": round(restore * rng.uniform(0.6, 1.4), 2) if i in failed else None})
    return events


def dora(events: list[dict], teams: int) -> dict:
    failures = [e for e in events if e["failed"]]
    return {
        "deploys_per_team_week": round(len(events) / (teams * WEEKS), 1),
        "lead_time_hours": round(median(e["lead_hours"] for e in events), 1),
        "change_failure_percent": round(100 * len(failures) / len(events), 1),
        "restore_hours": round(median(e["restore_hours"] for e in failures), 1) if failures else 0.0,
    }


def scorecard() -> dict:
    events = history()
    golden = [t for t in TEAMS if t[1]]
    other = [t for t in TEAMS if not t[1]]
    rows = []
    for team, on_path, *_, dx, friction, devs in TEAMS:
        rows.append({"team": team, "golden_path": on_path, "developers": devs, "dx_score": dx, "hours_lost_per_dev_week": round(math.fsum(friction.values()), 1),
                     **dora([e for e in events if e["team"] == team], 1)})
    ranked = []
    for key, (work, share, weeks) in INVESTMENTS.items():
        saved = math.fsum(t[7][key] * t[8] * share for t in TEAMS)
        ranked.append({"friction": key, "work": work, "hours_saved_per_week": round(saved, 1), "engineer_weeks": weeks, "payback_weeks": round(weeks * 40 / saved, 1)})
    ranked.sort(key=lambda r: r["payback_weeks"])
    return {
        "weeks": WEEKS,
        "adoption": {"teams_on_path": len(golden), "teams": len(TEAMS), "developers_percent": round(100 * sum(t[8] for t in golden) / sum(t[8] for t in TEAMS))},
        "golden": dora([e for e in events if e["golden"]], len(golden)),
        "other": dora([e for e in events if not e["golden"]], len(other)),
        "teams": rows,
        "investments": ranked,
    }
