"""SLI, burn rate and the gate decision. Plain arithmetic, no I/O."""

PAGE_BURN = 14.4  # 2% of a 30 day budget in one hour (Google SRE Workbook, multiwindow burn-rate alerts)
TICKET_BURN = 6.0
MIN_REQUESTS = 1000
WINDOW_MINUTES_30D = 30 * 24 * 60


def ratio(bad: float, total: float) -> float:
    return bad / total if total else 0.0


def burn_rate(bad: float, total: float, slo: float) -> float:
    return ratio(bad, total) / (1 - slo)


def window_burn(bad: list[int], total: list[int], slo: float, minutes: int) -> float:
    return burn_rate(sum(bad[-minutes:]), sum(total[-minutes:]), slo)


def first_page_minute(bad: list[int], total: list[int], slo: float) -> int | None:
    """First minute at which both the 1 hour (so far) and the 5 minute burn rates are over the page threshold."""
    for end in range(5, len(total) + 1):
        b, t = bad[:end], total[:end]
        if window_burn(b, t, slo, 60) >= PAGE_BURN and window_burn(b, t, slo, 5) >= PAGE_BURN:
            return end
    return None


def budget_left(used_before: float, bad: int, total: int, slo: float, monthly_requests: int) -> float:
    allowed = (1 - slo) * monthly_requests
    return 1 - used_before - ratio(bad, allowed)


def decide(requests: int, burns: list[float], paged: bool, left: float) -> tuple[str, str]:
    worst = max(burns)
    if paged:
        return "ROLL_BACK", f"The page alert fired: AWS is spending error budget {worst:.0f} times faster than allowed."
    if requests < MIN_REQUESTS:
        return "HOLD", f"Only {requests} requests reached AWS. At least {MIN_REQUESTS} are needed to judge this step."
    if worst >= TICKET_BURN:
        return "HOLD", f"Burn rate {worst:.1f} is over the ticket threshold of {TICKET_BURN:.0f}."
    if left < 0.2:
        return "HOLD", "Less than 20% of the 30 day error budget is left."
    return "PROCEED", "AWS is within both objectives. The next step is safe to take."
