"""Deterministic legal-plan rules: matter types, coverage and eligibility arithmetic."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

MATTER_TYPES: list[tuple[str, str]] = [
    ("will_estate", "Will and estate planning"),
    ("contract_review", "Contract review"),
    ("family_consult", "Family law consultation"),
    ("identity_theft", "Identity theft defense"),
]
MATTER_LABELS = dict(MATTER_TYPES)


@dataclass(frozen=True)
class Coverage:
    matter_type: str
    coverage_percent: int
    waiting_days: int
    requires_approval: bool


@dataclass(frozen=True)
class MemberFacts:
    status: str
    plan_code: str
    coverage_start: date


@dataclass(frozen=True)
class Decision:
    eligible: bool
    reasons: list[str]
    coverage_percent: int
    waiting_days: int
    days_enrolled: int


def evaluate_eligibility(
    member: MemberFacts,
    matter_type: str,
    feed: dict,
    coverage: Coverage | None,
    today: date,
) -> Decision:
    """Decide one member's eligibility for one matter type from the employer feed and the plan rule."""
    reasons: list[str] = []
    days_enrolled = (today - member.coverage_start).days
    feed_status = str(feed.get("status", ""))
    if feed_status != "active":
        reasons.append(f"Employer feed reports coverage status '{feed_status or 'unknown'}'.")
    if member.status != "active":
        reasons.append(f"Internal member record is '{member.status}', not active.")
    if feed.get("plan_code") and feed["plan_code"] != member.plan_code:
        reasons.append(f"Employer feed plan {feed['plan_code']} does not match member plan {member.plan_code}.")
    if coverage is None:
        reasons.append(f"The plan has no rule for {MATTER_LABELS.get(matter_type, matter_type)}.")
        return Decision(False, reasons, 0, 0, days_enrolled)
    if coverage.coverage_percent <= 0:
        reasons.append(f"This plan does not cover {MATTER_LABELS.get(matter_type, matter_type)}.")
    if days_enrolled < coverage.waiting_days:
        reasons.append(
            f"Waiting period is {coverage.waiting_days} days; the member has been enrolled {max(days_enrolled, 0)} days."
        )
    return Decision(not reasons, reasons, coverage.coverage_percent, coverage.waiting_days, days_enrolled)


def coverage_line(label: str, coverage: Coverage | None) -> str:
    """One plain sentence describing a plan rule for a matter type."""
    if coverage is None or coverage.coverage_percent <= 0:
        return f"{label}: not covered under this plan."
    wait = "no waiting period" if coverage.waiting_days == 0 else f"a {coverage.waiting_days}-day waiting period"
    approval = ", prior approval required" if coverage.requires_approval else ""
    return f"{label}: covered at {coverage.coverage_percent}% after {wait}{approval}."


@dataclass(frozen=True)
class Window:
    opens_on: date
    closes_on: date


def window_state(window: Window | None, today: date) -> str:
    """One word for where an employer's open-enrollment window stands on a given day."""
    if window is None:
        return "none"
    if today < window.opens_on:
        return "upcoming"
    if today > window.closes_on:
        return "closed"
    return "open"


def evaluate_election(member_status: str, current_plan: str, new_plan: str, window: Window | None, today: date) -> list[str]:
    """Plain-language reasons an election is refused; an empty list means it can proceed."""
    reasons: list[str] = []
    if member_status != "active":
        reasons.append(f"Member record is '{member_status}', so no election can be taken.")
    state = window_state(window, today)
    if state == "none":
        reasons.append("The employer has no enrollment window on file.")
    elif state == "upcoming" and window:
        reasons.append(f"Enrollment opens {window.opens_on.isoformat()}; today is {today.isoformat()}.")
    elif state == "closed" and window:
        reasons.append(f"Enrollment closed {window.closes_on.isoformat()}; changes wait for the next window.")
    if current_plan == new_plan:
        reasons.append(f"The member is already on {new_plan}; nothing to change.")
    return reasons
