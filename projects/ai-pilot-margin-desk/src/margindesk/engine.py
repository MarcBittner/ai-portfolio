"""What a pilot really adds in its first twelve months, and which set of pilots to scale this quarter."""
import math
from dataclasses import dataclass, field, replace

from .models import Economics, Limits, Pilot

SURENESS = {"95": 1.645, "80": 0.842, "middle": 0.0}  # one-sided
Z95 = SURENESS["95"]
Z_POWER = 0.842  # a test that succeeds 4 times out of 5 if the effect is as assumed
MAX_TEST_WEEKS = 26
MIN_TEST_WEEKS = 2  # weekdays and paydays even out
YEAR = 52


class BadReview(ValueError):
    pass


@dataclass
class Step:
    key: str
    amount: float


@dataclass
class TestPlan:
    per_arm: int
    weeks: int
    gain: float  # the gain the size is meant for; a smaller one would need more people


@dataclass
class Assessment:
    id: str
    decision: str  # candidate | scale | queue | fix | test | stop
    reason: str
    also: list[str]
    counted: float
    net_mid: float | None
    net_low: float | None
    rate_ai: float
    rate_control: float | None
    lift: float | None
    lift_low: float | None
    lift_high: float | None
    break_even_lift: float | None
    break_even_margin: float | None
    hours_mid: float | None
    bridge: list[Step]
    test: TestPlan | None = None
    safety_rate: float | None = None
    safety_upper: float | None = None
    safety_checks_needed: int | None = None
    removed_units: float = 0
    blocked_by: list[str] = field(default_factory=list)
    swap_cost: float | None = None
    swap_drops: list[str] = field(default_factory=list)


@dataclass
class Review:
    pilots: list[Assessment]
    claimed_total: float
    stands_total: float
    plan_total: float
    used_weeks: float
    used_cash: float


def standard_error(p: Pilot) -> float:
    # Agresti-Caffo: one success and one failure are added to each group, so 0 of n is not read as certainty.
    a, c = p.ai, p.control
    ra, rc = (a.successes + 1) / (a.units + 2), (c.successes + 1) / (c.units + 2)
    return math.sqrt(ra * (1 - ra) / (a.units + 2) + rc * (1 - rc) / (c.units + 2))


def wilson_upper(bad: int, checked: int) -> float:
    r, z2 = bad / checked, Z95 * Z95
    mid = r + z2 / (2 * checked)
    spread = Z95 * math.sqrt(r * (1 - r) / checked + z2 / (4 * checked * checked))
    return (mid + spread) / (1 + z2 / checked)


def safety_checks_needed(bad: int, checked: int, limit: float) -> int | None:
    """Results to check in total before the limit is shown to hold, if the bad share stays as it is."""
    if bad / checked >= limit:
        return None
    lo, hi = checked, checked
    while wilson_upper(math.ceil(bad * hi / checked), hi) > limit:
        hi *= 2
        if hi > 1e12:
            return None
    while lo < hi:
        mid = (lo + hi) // 2
        if wilson_upper(math.ceil(bad * mid / checked), mid) <= limit:
            hi = mid
        else:
            lo = mid + 1
    return hi


def is_fair(p: Pilot) -> bool:
    return p.comparison == "random" and p.control is not None


def has_money(p: Pilot) -> bool:
    return p.orders_per_success is not None if p.value_kind == "orders" else p.budget_cut > 0


def value_per_success(p: Pilot, econ: Economics) -> float:
    if p.value_kind == "orders":
        return (p.orders_per_success or 0) * econ.order_margin
    return p.minutes_per_success / 60 * p.hourly_cost


def live_share(p: Pilot) -> float:
    return (YEAR - p.build_weeks) / YEAR


def giveaway_gap(p: Pilot) -> float:
    base = p.control.giveaways / p.control.units if is_fair(p) else 0
    return p.ai.giveaways / p.ai.units - base


def yearly(p: Pilot, econ: Economics, lift: float, volume: float) -> float:
    """Margin added in a full year at this lift, before the tool's own costs."""
    gross = volume * lift * value_per_success(p, econ)
    if p.value_kind == "hours":
        gross = min(gross, p.budget_cut)
    return gross - volume * giveaway_gap(p)


def net(p: Pilot, econ: Economics, lift: float, volume: float) -> float:
    return (yearly(p, econ, lift, volume) - p.run_cost) * live_share(p) - p.setup_cost


def cost_per_unit(p: Pilot, volume: float) -> float:
    return (p.run_cost + p.setup_cost / live_share(p)) / volume + giveaway_gap(p)


def break_even_lift(p: Pilot, econ: Economics) -> float | None:
    if not has_money(p):
        return None
    need = cost_per_unit(p, p.annual_units)
    if p.value_kind == "hours" and need * p.annual_units >= p.budget_cut:
        return None
    return need / value_per_success(p, econ)


def plan_test(p: Pilot, econ: Economics, z: float) -> TestPlan:
    floor = break_even_lift(p, econ) or 0
    if is_fair(p):
        lift = p.ai.successes / p.ai.units - p.control.successes / p.control.units
        grow = max(1.0, ((z + Z_POWER) * standard_error(p) / (lift - floor)) ** 2)
        per_arm = math.ceil(grow * max(p.ai.units, p.control.units))
        extra = (grow - 1) * (p.ai.units + p.control.units)
    else:
        rate = (p.ai.successes + 1) / (p.ai.units + 2)
        lift = rate / 3  # nobody knows the gain yet: allow that a third of the successes are the tool's doing
        if p.control:
            seen = p.ai.successes / p.ai.units - p.control.successes / p.control.units
            lift = min(lift, seen) if seen > 0 else lift
        if lift <= 1.5 * floor:
            lift = min(1.5 * floor, (floor + rate) / 2)
        per_arm = math.ceil(2 * rate * (1 - rate) * ((z + Z_POWER) / (lift - floor)) ** 2)
        extra = 2 * per_arm
    return TestPlan(per_arm, max(MIN_TEST_WEEKS, math.ceil(extra / (p.annual_units / YEAR))), lift)


def build_bridge(p: Pilot, econ: Economics, lift_low: float | None, removed: float) -> list[Step]:
    per = value_per_success(p, econ)
    steps: list[Step] = []
    left = p.claim

    def take(key: str, amount: float):
        nonlocal left
        steps.append(Step(key, amount))
        left += amount

    if not is_fair(p):
        take("no_comparison", -left)
        return steps
    if p.value_kind == "orders" and p.orders_per_success is None:
        take("no_order_link", -left)
        return steps
    face = econ.order_value * p.orders_per_success if p.value_kind == "orders" else per
    rate_c = p.control.successes / p.control.units
    lift = p.ai.successes / p.ai.units - rate_c
    all_ai = p.annual_units * p.ai.successes / p.ai.units * face
    if p.claim >= 0.8 * all_ai:
        take("claim_gap", all_ai - p.claim)
        take("anyway", -p.annual_units * rate_c * face)
    else:
        take("recount", p.annual_units * lift * face - p.claim)
    if p.value_kind == "orders":
        take("not_margin", -p.annual_units * lift * (face - per))
    take("chance", -p.annual_units * (lift - lift_low) * per)
    if p.value_kind == "hours":
        if p.budget_cut <= 0:
            take("no_budget_line", -left)
            return steps
        take("no_budget_line", min(0.0, p.budget_cut - left))
    take("giveaways", -p.annual_units * giveaway_gap(p))
    if removed:
        take("overlap", yearly(p, econ, lift_low, p.annual_units - removed) - left)
    take("not_live", -left * (1 - live_share(p)))
    take("run_cost", -p.run_cost * live_share(p))
    take("setup_cost", -p.setup_cost)
    return steps


def assess(p: Pilot, econ: Economics, z: float, removed: float = 0) -> Assessment:
    rate_ai = p.ai.successes / p.ai.units
    fair, money = is_fair(p), has_money(p)
    rate_c = p.control.successes / p.control.units if p.control else None
    lift = low = high = net_mid = net_low = hours = None
    if fair:
        spread = z * standard_error(p)
        lift = rate_ai - rate_c
        low, high = lift - spread, lift + spread
        if p.value_kind == "hours":
            hours = p.annual_units * lift * p.minutes_per_success / 60
        if money:
            net_mid = net(p, econ, lift, p.annual_units)
            net_low = net(p, econ, low, p.annual_units)

    s = p.safety
    upper = wilson_upper(s.bad, s.checked) if s else None
    unsafe = bool(s) and s.bad / s.checked > s.limit_pct / 100
    unproven = bool(s) and not unsafe and upper > s.limit_pct / 100

    # The first entry is the decision; the rest are still open after it is dealt with.
    found: list[tuple[str, str]] = []
    test = None
    if fair:
        if money and net_mid <= 0:
            may_pay = net(p, econ, high, p.annual_units) > 0
            found.append(("stop", "no_gain_shown" if may_pay else "loses_money"))
        elif not money and lift <= 0:
            found.append(("stop", "no_effect"))
        elif money and net_low <= 0:
            test = plan_test(p, econ, z)
            if test.weeks > MAX_TEST_WEEKS:
                found.append(("stop", "cannot_settle"))
    elif money and net(p, econ, rate_ai, p.annual_units) <= 0:
        found.append(("stop", "best_case_loses"))
    else:
        test = plan_test(p, econ, z)
        if test.weeks > MAX_TEST_WEEKS:
            found.append(("stop", "cannot_settle"))
    if unsafe:
        found.append(("fix", "unsafe"))
    if not fair and test and test.weeks <= MAX_TEST_WEEKS:
        found.append(("test", "no_comparison"))
    if not money:
        found.append(("fix", "no_order_link" if p.value_kind == "orders" else "no_budget_line"))
    if fair and test and test.weeks <= MAX_TEST_WEEKS:
        found.append(("test", "too_small"))
    if unproven:
        found.append(("fix", "safety_unproven"))
    decision, reason = found[0] if found else ("candidate", "pays")

    counted = 0.0
    if fair and money:
        counted = net(p, econ, low, p.annual_units - removed) if p.annual_units > removed \
            else -p.run_cost * live_share(p) - p.setup_cost
    margin_floor = None
    if fair and money and p.value_kind == "orders" and low > 0:
        margin_floor = max(0.0, cost_per_unit(p, p.annual_units) / low / p.orders_per_success)
    return Assessment(
        id=p.id, decision=decision, reason=reason, also=[r for _, r in found[1:]], counted=counted,
        net_mid=net_mid, net_low=net_low, rate_ai=rate_ai, rate_control=rate_c, lift=lift, lift_low=low,
        lift_high=high, break_even_lift=break_even_lift(p, econ), break_even_margin=margin_floor,
        hours_mid=hours, bridge=build_bridge(p, econ, low, removed), test=test,
        safety_rate=s.bad / s.checked if s else None, safety_upper=upper,
        safety_checks_needed=safety_checks_needed(s.bad, s.checked, s.limit_pct / 100) if s else None,
        removed_units=removed,
    )


def check_links(pilots: list[Pilot]) -> None:
    ids = [p.id for p in pilots]
    if len(set(ids)) < len(ids):
        raise BadReview("A pilot is in this review twice. Give each one its own name.")
    by_id = {p.id: p for p in pilots}
    for p in pilots:
        seen, cur = {p.id}, p
        while cur.takes_from:
            if cur.takes_from not in by_id:
                raise BadReview(f"{cur.name} works on people left over by a pilot that is not in this review.")
            cur = by_id[cur.takes_from]
            if cur.id in seen:
                raise BadReview(f"{p.name}: the pilots feed each other in a circle. Remove one link.")
            seen.add(cur.id)


def review(econ: Economics, limits: Limits, pilots: list[Pilot]) -> Review:
    check_links(pilots)
    z = SURENESS[limits.sureness]
    by_id = {p.id: p for p in pilots}
    alone = [assess(p, econ, z) for p in pilots]
    picks = [p for p, a in zip(pilots, alone, strict=True) if a.decision == "candidate"]
    bit = {p.id: 1 << i for i, p in enumerate(picks)}
    cache: dict[tuple[str, int], tuple[float, float]] = {}

    ancestors: dict[str, int] = {}
    for p in pilots:
        mask, cur = 0, p
        while cur.takes_from:
            mask |= bit.get(cur.takes_from, 0)
            cur = by_id[cur.takes_from]
        ancestors[p.id] = mask

    def in_plan(p: Pilot, mask: int) -> tuple[float, float]:
        """(units already taken upstream, counted profit) when the pilots in mask are live."""
        key = (p.id, mask & ancestors[p.id])
        if key in cache:
            return cache[key]
        gone = 0.0
        if p.takes_from and mask & bit.get(p.takes_from, 0):
            up = by_id[p.takes_from]
            up_gone, _ = in_plan(up, mask)
            lift = up.ai.successes / up.ai.units - up.control.successes / up.control.units
            gone = min(p.annual_units, max(0.0, lift) * (up.annual_units - up_gone) * live_share(up))
        cache[key] = gone, assess(p, econ, z, gone).counted
        return cache[key]

    def fits(chosen: list[Pilot]) -> list[str]:
        broken = []
        if sum(p.build_weeks for p in chosen) > limits.build_weeks + 1e-9:
            broken.append("weeks")
        if sum(p.setup_cost for p in chosen) > limits.cash + 1e-9:
            broken.append("cash")
        teams = [p.team.casefold() for p in chosen]
        if any(teams.count(t) > limits.rollouts_per_team for t in teams):
            broken.append("team")
        return broken

    def members(mask: int) -> list[Pilot]:
        return [p for p in picks if mask & bit[p.id]]

    plans = []
    for mask in range(1 << len(picks)):
        chosen = members(mask)
        if not fits(chosen):
            total = sum(in_plan(p, mask)[1] for p in chosen)
            plans.append((round(total, 2), -sum(p.build_weeks for p in chosen), -mask))
    best = max(plans)
    plan_mask = -best[2]

    out = []
    for p, a in zip(pilots, alone, strict=True):
        gone, _ = in_plan(p, plan_mask)
        a = replace(assess(p, econ, z, gone), decision=a.decision, reason=a.reason)
        if a.decision == "candidate":
            if plan_mask & bit[p.id]:
                a.decision = "scale"
            else:
                a.decision = "queue"
                a.blocked_by = fits([*members(plan_mask), p]) or ["overlap"]
                if a.counted <= 0 and "overlap" not in a.blocked_by:
                    a.blocked_by.append("overlap")
                with_it = [x for x in plans if -x[2] & bit[p.id]]
                if with_it:
                    other = max(with_it)
                    a.swap_cost = best[0] - other[0]
                    a.swap_drops = [q.id for q in members(plan_mask & ~-other[2])]
        out.append(a)
    chosen = members(plan_mask)
    return Review(
        pilots=out, claimed_total=sum(p.claim for p in pilots),
        stands_total=sum(a.net_low for a in alone if a.decision == "candidate"),
        plan_total=sum(a.counted for a in out if a.decision == "scale"),
        used_weeks=sum(p.build_weeks for p in chosen), used_cash=sum(p.setup_cost for p in chosen),
    )
