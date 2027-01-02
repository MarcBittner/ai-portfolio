"""Turns the numbers of one press into the words on the page."""

from functools import cache

from .buyers import BANKS, BRANDS, BUYERS, PRICES, SOFTWARE
from .engine import (
    COSTS,
    FIELD_WEEKS,
    HOUR_RATE,
    HOURS,
    HOURS_PER_WEEK,
    STAGE_CHANCE,
    TARGET,
    TENTHS,
    WEEKS,
    amount,
    odds,
    quarter,
    weighted_pipeline,
)

GROUPS = (BANKS, BRANDS, SOFTWARE)


def money(value: float) -> str:
    whole = round(value)
    return f"-${-whole:,}" if whole < 0 else f"${whole:,}"


def chance_text(chance: float) -> str:
    if chance == 0:
        return "0 %"
    if chance < 0.01:
        return "under 1 %"
    if 0.99 < chance < 1 - 1e-12:
        return "over 99 %"
    return f"{round(chance * 100)} %"


@cache
def worked(price: int) -> tuple[dict, dict]:
    return quarter(BUYERS, price), quarter(BUYERS, price, scale=2 / 3)


def out_by_group(price: int) -> dict[str, int]:
    return {g: sum(b.group == g and price > b.highest for b in BUYERS) for g in GROUPS}


def most_out(price: int) -> str:
    counts = out_by_group(price)
    top = max(counts.values())
    names = [g for g in GROUPS if counts[g] == top]
    return f"{' and '.join(names)} ({top} of 8{' each' if len(names) > 1 else ''})"


def holds_back(price: int, result: dict) -> tuple[str, str]:
    """Buyers or hours, whichever keeps more average money out of the quarter."""
    lost = sum(
        amount(b, price) * STAGE_CHANCE[b.stage] for b in BUYERS if odds(b, price) == 0
    )
    waiting = result["waiting"]
    said_no = len(BUYERS) - result["buyers_in"]
    if lost > waiting:
        return "buyers", (
            f"Buyers hold this price back: {said_no} of 24 buyers said no at {money(price)}, "
            f"most of them {most_out(price)}. Their yes would have been worth "
            f"{money(lost)} on average, against {money(waiting)} waiting for the expert."
        )
    if waiting > 0:
        return "hours", (
            f"Hours hold this price back: on average {result['studies_waiting']:.1f} sold "
            f"studies wait for the expert past week 13, worth {money(waiting)}. "
        ) + (
            f"Buyers who said no at this price would have added {money(lost)}."
            if said_no
            else "No buyer said no at this price."
        )
    return "neither", "Neither buyers nor hours hold this price back."


def plan_text(price: int, result: dict, lower: dict) -> str:
    said_no = len(BUYERS) - result["buyers_in"]
    fallout = f"{said_no} of 24 say no, most among {most_out(price)}" if said_no else "none"
    return "\n".join(
        [
            "New research service, first quarter (13 weeks). Made-up buyers, prices and hours.",
            f"Prices: Quick {money(price * TENTHS['quick'] // 10)}, Standard {money(price)}, "
            f"Deep {money(price * TENTHS['deep'] // 10)}.",
            f"Chance of {money(TARGET)} from studies delivered: {chance_text(result['chance'])} "
            f"(every chance a third lower: {chance_text(lower['chance'])}).",
            f"Delivered this quarter, average: {money(result['delivered'])}.",
            f"Sold but not finished by week 13, average: {money(result['waiting'])}.",
            f"Left after participants, software and expert pay, average: {money(result['left'])}.",
            f"Buyers dropping out at this price: {fallout}.",
            "Assumed chance of a sale: first talk 10 %, needs agreed 30 %, proposal sent 50 %, "
            "said yes but not signed 80 %.",
            f"Assumed: one expert, {HOURS_PER_WEEK} hours a week at ${HOUR_RATE}; buyers answer "
            "independently of each other.",
            "24 talks are leads, not a survey.",
        ]
    )


def report(price: int) -> dict:
    result, lower = worked(price)
    all_results = {p: worked(p)[0] for p in PRICES}
    best_chance = max(PRICES, key=lambda p: all_results[p]["chance"])
    most_left = max(PRICES, key=lambda p: all_results[p]["left"])
    kind, sentence = holds_back(price, result)

    why_zero = ""
    if result["reachable"] < TARGET:
        why_zero = (
            f"No mix of these buyers reaches {money(TARGET)} in the expert's hours "
            "at this price."
        )
        all_in = sum(amount(b, price) for b in BUYERS if price <= b.highest)
        if all_in < TARGET:
            why_zero += f" Even every buyer still in, added up, is only {money(all_in)}."

    if best_chance == most_left:
        verdict = f"{money(best_chance)} has both the best chance and the most money left."
    else:
        verdict = (
            f"The best chance is at {money(best_chance)}, the most money left at "
            f"{money(most_left)}. Which matters more is your call."
        )

    rows = []
    for b in BUYERS:
        inside = price <= b.highest
        rows.append(
            {
                "name": b.name,
                "group": b.group,
                "study": b.study.capitalize(),
                "highest": money(b.highest),
                "stage": b.stage,
                "week": b.week,
                "in": inside,
                "reason": f"In: would pay {money(price)}"
                if inside
                else f"Out: said no above {money(b.highest)}",
            }
        )

    return {
        "price": price,
        "chance": chance_text(result["chance"]),
        "chance_fraction": result["chance"],
        "headline": f"At {money(price)} the chance of reaching {money(TARGET)} is "
        f"{chance_text(result['chance'])}.",
        "why_zero": why_zero,
        "lower": f"If every chance is a third lower: {chance_text(lower['chance'])}.",
        "delivered": money(result["delivered"]),
        "waiting": money(result["waiting"]),
        "left": money(result["left"]),
        "pipeline": money(weighted_pipeline(BUYERS, price)),
        "holds_kind": kind,
        "holds": sentence,
        "verdict": verdict,
        "prices": [
            {
                "price": p,
                "label": money(p),
                "chosen": p == price,
                "buyers_in": all_results[p]["buyers_in"],
                "chance": chance_text(all_results[p]["chance"]),
                "delivered": money(all_results[p]["delivered"]),
                "left": money(all_results[p]["left"]),
                "best_chance": p == best_chance,
                "most_left": p == most_left,
            }
            for p in PRICES
        ],
        "buyers": rows,
        "plan": plan_text(price, result, lower),
        "assumptions": {
            "hours_per_week": HOURS_PER_WEEK,
            "weeks": WEEKS,
            "hour_rate": HOUR_RATE,
            "pay": money(result["pay"]),
            "studies": [
                {
                    "study": s.capitalize(),
                    "price": money(price * TENTHS[s] // 10),
                    "hours": HOURS[s],
                    "cost": money(COSTS[s]),
                    "field_weeks": FIELD_WEEKS[s],
                }
                for s in TENTHS
            ],
        },
    }
