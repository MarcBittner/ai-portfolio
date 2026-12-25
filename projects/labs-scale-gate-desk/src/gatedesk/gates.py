"""The gate: five proofs, one time box, and the decision they allow."""

from __future__ import annotations

from dataclasses import dataclass

from .models import Bet, Rules


@dataclass
class Check:
    key: str
    ok: bool
    says: str
    # What the lead has to bring when the check is not met.
    todo: str = ""


@dataclass
class Judgement:
    verdict: str
    counted: float
    checks: list[Check]
    why: str


def improvement_pct(bet: Bet) -> float | None:
    e = bet.evidence
    if e.before is None or e.after is None or e.before == 0:
        return None
    gain = (e.before - e.after) if bet.better == "lower" else (e.after - e.before)
    return 100 * gain / e.before


def run_cost_k(bet: Bet) -> float:
    """Model and platform spend per month at full use, in thousands of dollars."""
    return bet.uses_per_month * bet.cost_per_use / 1000


def number(x: float) -> str:
    return f"{x:,.1f}".removesuffix(".0")


def _owner(bet: Bet) -> Check:
    if bet.evidence.owner_signed:
        return Check("owner", True, "The process owner signed for the benefit.")
    said = "has not signed for the benefit" if bet.evidence.owner_signed is False else "is not mentioned"
    return Check("owner", False, f"The process owner {said}.", "a process owner who signs for the benefit")


def _used(bet: Bet, rules: Rules) -> Check:
    need = rules.scale_use_pct if bet.asks == "scale" else rules.transfer_use_pct
    e = bet.evidence
    if e.active_users is None or not e.target_users:
        return Check("used", False, "No count of weekly users among the target group.",
                     f"weekly use by {number(need)}% of the target users")
    share = 100 * e.active_users / e.target_users
    says = f"{e.active_users} of {e.target_users} target users each week, {number(share)}%. Needs {number(need)}%."
    return Check("used", share >= need - 1e-9, says, f"weekly use by {number(need)}% of the target users")


def _works(bet: Bet, rules: Rules) -> Check:
    got, cases, target = improvement_pct(bet), bet.evidence.cases, number(bet.target_pct)
    if got is None or cases is None:
        return Check("works", False, "No before and after with a number of cases.",
                     f"a before and after on {rules.min_cases} cases")
    way = "better" if got >= 0 else "worse"
    says = f"{number(abs(got))}% {way} on {cases} cases. Target set at the start: {target}%."
    if cases < rules.min_cases:
        return Check("works", False, f"{says} Too few cases, needs {rules.min_cases}.",
                     f"{rules.min_cases - cases} more measured cases")
    return Check("works", got >= bet.target_pct - 1e-9, says, f"an improvement of {target}%")


def _gateway(bet: Bet) -> Check:
    on = bet.evidence.on_gateway
    if on:
        return Check("gateway", True, "All model calls go through the gateway.")
    says = "Not all model calls go through the gateway." if on is False else "The update does not say if calls go through the gateway."
    return Check("gateway", False, says, "all model calls through the gateway")


def _pays(bet: Bet, rules: Rules) -> Check:
    share = 100 * run_cost_k(bet) / (bet.benefit_k / 12)
    says = (f"${number(run_cost_k(bet))}k a month to run at full use, {number(share)}% of the benefit. "
            f"Limit {number(rules.max_cost_pct)}%.")
    return Check("pays", share <= rules.max_cost_pct + 1e-9, says,
                 f"running cost under {number(rules.max_cost_pct)}% of the benefit")


def judge(bet: Bet, rules: Rules) -> Judgement:
    checks = [_owner(bet), _used(bet, rules), _works(bet, rules), _gateway(bet), _pays(bet, rules)]
    missing = [c for c in checks if not c.ok]
    odds = rules.odds_pct / 100
    if not missing:
        if bet.asks == "continue":
            return Judgement("transfer", 1, checks, "All five proofs are in. It is ready sooner than its lead asks.")
        return Judgement(bet.asks, 1, checks, "All five proofs are in.")
    todo = "; ".join(c.todo for c in missing)
    if not bet.extension_used:
        return Judgement("continue", odds, checks, f"One extension, to bring: {todo}.")
    got = improvement_pct(bet)
    measured_miss = got is not None and (bet.evidence.cases or 0) >= rules.min_cases and got < bet.target_pct
    counted = min(1, max(0, got / bet.target_pct)) if measured_miss else 0
    return Judgement("stop", counted, checks, f"The extension is used up and this is still missing: {todo}.")
