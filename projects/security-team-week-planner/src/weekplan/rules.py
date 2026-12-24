"""Priority, fix dates and red lines. Red lines are rules: no price in the plan can buy them off."""

from datetime import date, timedelta

from .models import Item, Policy

DATA_NAMES = {"card": "card data", "identity": "traveler identity data", "customer": "customer data",
              "none": "no sensitive data"}
DATA_START = {"card": 2, "identity": 2, "customer": 3, "none": 4}
SEVERITY = {"critical": -1, "high": 0, "medium": 1, "low": 2}
CARD_CRITICAL_DAYS = 30


def level(item: Item) -> tuple[int, list[str]]:
    points = DATA_START[item.data]
    steps = [f"Starts at P{points}: {DATA_NAMES[item.data]} behind it"]

    def move(by: int, why: str) -> None:
        nonlocal points
        points += by
        steps.append(f"{abs(by)} {'up' if by < 0 else 'down'}: {why}")

    if item.exposure in ("internet", "partner"):
        reach = "the internet" if item.exposure == "internet" else "a partner API"
        move(-1, f"reachable from {reach}")
    if SEVERITY[item.severity]:
        move(SEVERITY[item.severity], f"scanner severity is {item.severity}")
    if item.exploited:
        move(-1, "attackers are using it now")
    return min(4, max(1, points)), steps


def fix_due(item: Item, policy: Policy) -> tuple[date, str]:
    lvl, _ = level(item)
    days = policy.fix_days[lvl - 1]
    note = f"P{lvl}: {days} days to fix"
    if item.data == "card" and item.severity == "critical" and days > CARD_CRITICAL_DAYS:
        days = CARD_CRITICAL_DAYS
        note = f"P{lvl}, held to 30 days: a critical hole near card data (PCI DSS 6.3.3 gives one month to patch)"
    return item.arrived + timedelta(days=days), note


def weight(item: Item) -> int:
    """How much worse a missed date is than for the least important work."""
    if item.kind == "finding":
        return 5 - level(item)[0]
    if item.kind == "review":
        return 4 if item.data in ("card", "identity") else 2
    return 3 if item.audit else 1


def barred(item: Item, give: str) -> str | None:
    """The red line that rules this out, or None when it may be offered."""
    if give == "pause" and item.audit:
        return f"Auditors expect this: {item.audit}"
    if give == "light":
        if item.data in ("card", "identity"):
            return f"Touches {DATA_NAMES[item.data]}, so it gets a full review"
        if item.ai_acts:
            return "An AI feature that can act on a booking gets a full review"
    if give == "move_launch" and item.launch_fixed:
        return "The launch date is fixed by contract"
    if give == "vendor" and item.kind == "finding" and item.data == "card":
        return "A vendor working in the card environment becomes part of the PCI DSS scope (12.8)"
    if give == "extend_fix":
        if level(item)[0] == 1:
            return "A P1 fix date is never extended"
        if item.data == "card" and item.severity == "critical":
            return "A critical hole near card data is never extended"
    return None


GIVES = {
    "project": ("pause", "vendor"),
    "review": ("late_answer", "light", "vendor", "move_launch"),
    "finding": ("vendor", "extend_fix"),
}
