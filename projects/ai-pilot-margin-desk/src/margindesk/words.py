"""Every decision in plain words: why, and what has to happen next."""
from .engine import MAX_TEST_WEEKS, Assessment, Review, live_share, safety_checks_needed
from .models import Limits, Pilot

DECISIONS = {"scale": "Scale now", "queue": "Next in line", "fix": "Fix first", "test": "Test first", "stop": "Stop"}
STEPS = {
    "claim_gap": "Gap between the claim and the pilot's own counts",
    "recount": "Recounted from the pilot's own numbers",
    "anyway": "Would have happened without the tool",
    "not_margin": "Sales that are cost, not margin",
    "chance": "Room for chance: the low end, not the middle",
    "giveaways": "Extra discounts, refunds or ad spend",
    "overlap": "People another pilot in the plan reaches first",
    "no_budget_line": "Hours for which no budget falls",
    "no_comparison": "No fair comparison, so none of it counts yet",
    "no_order_link": "No orders tied to this metric, so none of it counts yet",
    "not_live": "Weeks before it is live",
    "run_cost": "Running cost while live",
    "setup_cost": "One-off cost",
}


def usd(x: float) -> str:
    sign, x = ("-" if x < -0.5 else ""), abs(x)
    if x >= 999_500:
        return f"{sign}${x / 1e6:.1f}M"
    return f"{sign}${x / 1000:.0f}K" if x >= 9_950 else f"{sign}${x:,.0f}"


def num(x: float) -> str:
    return f"{x:,.0f}" if x == round(x) or x >= 100 else f"{x:.1f}"


def about(n: int) -> str:
    """Rounded up to three figures: a test size is a plan, not a measurement."""
    step = 10 ** max(0, len(str(n)) - 3)
    return f"{-(-n // step) * step:,}"


def points(x: float) -> str:
    digits = 1 if abs(x) >= 0.001 else 3
    return f"{abs(x) * 100:.{digits}f} points"


def listing(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def lift_text(p: Pilot, a: Assessment) -> str:
    return f"“{p.success_name}” was {points(a.lift)} {'higher' if a.lift > 0 else 'lower'} with the tool"


def reason_text(reason: str, p: Pilot, a: Assessment) -> str:
    s = p.safety
    if reason == "unsafe":
        return (f"{s.bad:,} of {s.checked:,} checked results broke the rule “{s.name}”. "
                f"That is {a.safety_rate:.1%}; the limit is {s.limit_pct:g}%.")
    if reason == "safety_unproven":
        return (f"{s.bad:,} bad in {s.checked:,} checked still allows a true rate of {a.safety_upper:.1%}. "
                f"The limit is {s.limit_pct:g}%.")
    if reason == "no_comparison":
        if p.comparison == "before":
            return "It compares one period with another. Season, price and promotions changed too."
        return "No group without the tool is reported, so nobody can say how many would have done the same without it."
    if reason == "no_order_link":
        moved = f"{lift_text(p, a)}. " if a.lift is not None else ""
        return moved + "No orders are tied to it yet, so it is a signal, not money."
    if reason == "no_budget_line":
        freed = f"It frees {num(a.hours_mid)} hours a year. " if a.hours_mid is not None else ""
        return freed + "No budget falls because of that, so it is spare time, not money."
    if reason == "too_small":
        return (f"The middle estimate pays ({usd(a.net_mid)}), the low end does not ({usd(a.net_low)}). "
                "The test was too small to tell.")
    if reason == "cannot_settle" and a.lift is None:
        return f"There is no fair comparison, and a test that settles it takes longer than {MAX_TEST_WEEKS} weeks."
    if reason == "cannot_settle":
        return f"The result could be chance, and a test that settles it takes longer than {MAX_TEST_WEEKS} weeks."
    if reason == "loses_money":
        if a.lift <= 0:
            return f"{lift_text(p, a)}. It costs money and brings none."
        return f"{lift_text(p, a)}, but discounts and running costs take more than that brings."
    if reason == "no_gain_shown":
        counted = f"With {p.ai.units:,} and {p.control.units:,} counted"
        if a.lift <= 0:
            return f"{lift_text(p, a)}. {counted} that may be chance, but nothing here says it pays."
        return (f"{lift_text(p, a)}, too little to cover its costs. {counted} the true gain may be larger, "
                "but nothing here says so.")
    if reason == "no_effect":
        return f"{lift_text(p, a)}. There is no gain to put a price on."
    if reason == "best_case_loses":
        return "Even if every success were the tool's doing, it would cost more than it brings."
    raise KeyError(reason)


def blocked_text(p: Pilot, a: Assessment, r: Review, limits: Limits, pilots: dict[str, Pilot]) -> str:
    parts = []
    for b in a.blocked_by:
        if b == "weeks":
            parts.append(f"It needs {num(p.build_weeks)} build weeks and "
                         f"{num(limits.build_weeks - r.used_weeks)} are left.")
        elif b == "cash":
            parts.append(f"It needs {usd(p.setup_cost)} one-off and {usd(limits.cash - r.used_cash)} is left.")
        elif b == "team":
            busy = [pilots[x.id].name for x in r.pilots
                    if x.decision == "scale" and pilots[x.id].team.casefold() == p.team.casefold()]
            parts.append(f"{p.team} already takes on {listing(busy)}." if busy
                         else f"{p.team} can take on no rollout this quarter.")
        else:
            up = pilots[p.takes_from].name if p.takes_from else "another pilot"
            parts.append(f"With {up} live, too few people are left for it to pay.")
    if a.swap_cost is None:
        parts.append("It does not fit this quarter's limits even on its own.")
    elif a.swap_drops:
        parts.append(f"Taking it now would push out {listing([pilots[i].name for i in a.swap_drops])} "
                     f"and cost {usd(a.swap_cost)}.")
    return " ".join(parts)


def why(p: Pilot, a: Assessment, r: Review, limits: Limits, pilots: dict[str, Pilot]) -> str:
    if a.decision == "scale":
        if p.value_kind == "hours":
            return (f"It frees {num(a.hours_mid)} hours a year and {usd(p.budget_cut)} of budget is cut. "
                    f"{usd(a.counted)} is left after costs.")
        return f"{lift_text(p, a)}. Even the low end leaves {usd(a.counted)} after costs."
    if a.decision == "queue":
        return f"It pays ({usd(a.counted)}). " + blocked_text(p, a, r, limits, pilots)
    return reason_text(a.reason, p, a)


def next_step(p: Pilot, a: Assessment) -> str:
    if a.decision == "scale":
        return f"Give it {num(p.build_weeks)} build weeks and {usd(p.setup_cost)} one-off."
    if a.decision == "queue":
        return "Keep the pilot as it is. Look again when a limit changes."
    if a.decision == "stop":
        return "Switch it off and give the time back to the team."
    step = {
        "unsafe": lambda: "Send these cases to a person. Then check "
                          f"{safety_checks_needed(0, 1, p.safety.limit_pct / 100):,} new results with none bad.",
        "safety_unproven": lambda: f"Check {a.safety_checks_needed:,} results in all, with bad ones no more common."
        if a.safety_checks_needed else "Lower the share of bad results, then check again.",
        "no_order_link": lambda: "Count the orders of people who came this way, in both groups.",
        "no_budget_line": lambda: "Name the contract, overtime or open post that ends. "
                                  f"It must be worth more than {usd(p.run_cost + p.setup_cost / live_share(p))} a year.",
        "too_small": lambda: f"Run the test about {a.test.weeks} weeks longer, to about {about(a.test.per_arm)} "
                             "in each group. That is enough if the gain stays as measured.",
        "no_comparison": lambda: f"Leave a random group without it: {about(a.test.per_arm)} in each group, "
                                 f"for {a.test.weeks} weeks or more. That is sized for a gain of {points(a.test.gain)}.",
    }
    return step[a.reason]()


def memo(r: Review, limits: Limits, pilots: dict[str, Pilot], texts: dict[str, dict]) -> str:
    sure = {"95": "low end, 95% sure", "80": "low end, 80% sure", "middle": "middle estimate"}[limits.sureness]
    lines = [
        "AI PILOTS: DECISIONS FOR THIS QUARTER", "",
        f"{len(r.pilots)} pilots claim {usd(r.claimed_total)} a year. {usd(r.stands_total)} stands up as margin after costs "
        f"in the first 12 months ({sure}).",
        f"The plan takes {usd(r.plan_total)} of it, with {num(r.used_weeks)} of {num(limits.build_weeks)} build weeks "
        f"and {usd(r.used_cash)} of {usd(limits.cash)} one-off cash.",
    ]
    for d, title in DECISIONS.items():
        rows = [a for a in r.pilots if a.decision == d]
        if rows:
            lines += ["", title.upper()]
            for a in rows:
                p, t = pilots[a.id], texts[a.id]
                lines.append(f"- {p.name} ({p.team}). {t['why']} Next: {t['next_step']}")
    lines += ["", "HOW THIS IS COUNTED",
              "Margin is counted only against a random group without the tool. Hours count only where a budget is cut. "
              "Revenue is not counted as profit. A customer won in the first 12 months counts with the orders of the 12 months "
              "after that, so part of the money comes later. The amount that stands up counts each pilot on its own; "
              "the plan leaves out people whom two of its pilots share."]
    return "\n".join(lines)
