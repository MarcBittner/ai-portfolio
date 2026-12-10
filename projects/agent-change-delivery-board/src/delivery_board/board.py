"""Delivery dates and quality numbers, computed from the change records."""

import math
from statistics import median

from delivery_board import data, tiers
from delivery_board.data import MILESTONES, OPEN, Change

# working days each stage still needs, by required tier
STAGE_DAYS = {
    "spec": {1: 1, 2: 1, 3: 2},
    "build": {1: 1, 2: 2, 3: 3},
    "review": {1: 0, 2: 1, 3: 2},
    "verify": {1: 1, 2: 1, 3: 2},
}
SIGNOFFS_PER_REVIEWER_PER_DAY = 0.5
BUFFER_DAYS = 2


def remaining_days(c: Change) -> int:
    start = data.STAGES.index(c.stage)
    return sum(STAGE_DAYS[s][c.tier] for s in data.STAGES[start:-1])


def needs_signoff(c: Change) -> bool:
    return c.tier == 3 and c.reviewed < 3


def forecast(reviewers: int = 1, dropped: frozenset[str] = frozenset()) -> list[dict]:
    """T3 sign-offs share one queue, served in promised-date order."""
    out, queued = [], 0
    for m in sorted(MILESTONES, key=lambda m: m.promised):
        changes = [c for c in OPEN if c.milestone == m.key and c.id not in dropped]
        signoffs = [c for c in changes if needs_signoff(c)]
        queued += len(signoffs)
        longest = max((remaining_days(c) for c in changes), default=0)
        queue_days = math.ceil(queued / (reviewers * SIGNOFFS_PER_REVIEWER_PER_DAY)) if signoffs else 0
        # the last change out of the queue still has to be verified
        queue_total = queue_days + STAGE_DAYS["verify"][3] if signoffs else 0
        need = max(longest, queue_total)
        done = data.add_workdays(data.AS_OF, need)
        slack = _workdays_between(done, m.promised)
        status = "late" if slack < 0 else "at_risk" if slack < BUFFER_DAYS else "on_track"
        cause = (
            f"{queued} changes are waiting for owner and security sign-off, with {reviewers} reviewer(s)"
            if queue_total > longest
            else f"the longest change still needs {longest} working days"
        )
        out.append(
            {
                "key": m.key,
                "name": m.name,
                "audience": m.audience,
                "promised": m.promised.isoformat(),
                "forecast": done.isoformat(),
                "slack_days": slack,
                "status": status,
                "cause": cause,
                "open": len(changes),
                "signoffs": len(signoffs),
                "changes": [view(c) for c in changes],
            }
        )
    return out


def _workdays_between(a, b) -> int:
    lo, hi, sign = (a, b, 1) if a <= b else (b, a, -1)
    n, d = 0, lo
    while d < hi:
        d = data.add_workdays(d, 1)
        n += 1
    return sign * n


def view(c: Change) -> dict:
    tier, why = tiers.required(list(c.touches), c.lines, c.has_tests)
    return {
        "id": c.id,
        "title": c.title,
        "author": c.author,
        "owner": c.owner,
        "stage": c.stage,
        "tier": tier,
        "tier_name": tiers.TIERS[tier][1],
        "why": why,
        "reviewed": c.reviewed,
        "under_reviewed": c.under_reviewed,
        "days_left": remaining_days(c) if c.stage != "released" else 0,
    }


def _stats(cs: list[Change]) -> dict:
    n = len(cs)
    return {
        "n": n,
        "escaped": sum(c.escaped for c in cs),
        "escaped_per_100": round(100 * sum(c.escaped for c in cs) / n, 1) if n else 0.0,
        "median_days": round(median(c.days for c in cs), 1) if n else 0.0,
        "skipped_review": sum(c.under_reviewed for c in cs),
    }


def quality() -> dict:
    h = data.history()
    agent = [c for c in h if c.author == "agent"]
    return {
        "released": len(h),
        "agent_share_pct": round(100 * len(agent) / len(h)),
        "agent": _stats(agent),
        "engineer": _stats([c for c in h if c.author == "engineer"]),
        "full_review": _stats([c for c in h if not c.under_reviewed]),
        "skipped_review": _stats([c for c in h if c.under_reviewed]),
        "by_tier": [
            {"tier": t, "name": tiers.TIERS[t][1], "rule": tiers.TIERS[t][2], **_stats([c for c in h if c.tier == t])}
            for t in (1, 2, 3)
        ],
        "escapes": [
            view(c) for c in h if c.escaped and c.under_reviewed
        ][:6],
    }


def blocked_releases() -> list[dict]:
    return [view(c) for c in OPEN if c.under_reviewed]
