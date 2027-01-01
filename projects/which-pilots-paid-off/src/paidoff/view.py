"""The words and figures the screen, the board page and the sum pages share.

Every figure has one key per idea, one text and one place in that idea's sum page, so the three cannot drift apart.
"""

from functools import lru_cache

import numpy as np

from paidoff.run import SMALL_SHARE, Idea, best_three, changes_needed, run

CLOSE = 0.15  # third and fourth place count as too close within this gap in their shares of draws
LONGER_UNTIL = "29 March 2027"
FINANCE_CHECK = "July 2027"


def dollars(x: float) -> str:
    sign = "−" if x < 0 else ""
    if abs(x) < 100_000:
        return f"{sign}${abs(x):,.0f}"
    return f"{sign}${abs(x) / 1e6:.1f} million"


def number(x: float) -> str:
    if abs(x) >= 1000:
        return f"{round(x, -2):,.0f}"
    return f"{x:.1f}"


def one_in(share: float) -> str:
    return f"1 in {max(1, round(1 / share))}"


@lru_cache(maxsize=12)
def figures(key: str) -> dict[str, str]:
    ideas = run()
    i = ideas[key]
    out = {
        "promised": dollars(i.promised),
        "measured": dollars(i.measured),
        "measured_low": dollars(i.measured_low),
        "measured_high": dollars(i.measured_high),
        "base": number(i.m.base),
        "with": number(i.m.before_after),
        "without": number(i.m.without),
        "changed": f"{i.log.changed:,}",
        "suggested": f"{i.log.suggested:,}",
        "followed": f"{i.log.followed:,}",
        "already": f"{i.log.already:,}",
    }
    if i.hours is not None:
        out["hours"] = f"{round(max(i.hours, 0), -2):,.0f}"
    if i.value is not None:
        out |= {
            "value": dollars(i.value), "low": dollars(i.low), "high": dollars(i.high),
            "target": number(i.m.base - i.effect), "top": f"{round(i.top_share * 100)}",
        }
    if i.through == "changed":
        share = changes_needed(ideas, key)
        out["needed"] = "no share" if share is None else one_in(share)
    return out


def reason(i: Idea) -> str:
    """One short sentence, figures as {key}."""
    if not i.m.can_tell:
        return "Cannot tell: the two groups already moved apart before the pilot began."
    if i.verdict == "Scale":
        return "Among the best three in {top} of 100 simulated runs."
    if i.verdict == "Measure longer":
        more = (f"{i.more_sites} more pilot sites would settle it." if i.more_sites
                else "More sites alone would not settle it.")
        return "In the best three in {top} of 100 simulated runs. " + more
    if i.through == "changed" and i.log.share < SMALL_SHARE:
        need = ("No share of changed plans would earn it a place." if figures(i.id)["needed"] == "no share"
                else "To earn a place: about {needed}.")
        return "Accurate, but it changed {changed} of {suggested} plans. " + need
    if i.info.get("named_hours") == 0:
        return "Saves {hours} hours a year, but no post, overtime or contract ends."
    if i.m.before_after > 0 and i.m.without >= 0.6 * i.m.before_after:
        return "Sites without it improved almost as much: {without} against {with} " + i.unit + "."
    if i.value <= 0:
        return "What it saves is less than it costs to run."
    return "Real but small: in the best three in {top} of 100 simulated runs."


def short_reason(i: Idea) -> str:
    if not i.m.can_tell:
        return "the two groups ran apart before"
    if i.through == "changed" and i.log.share < SMALL_SHARE:
        return "changed {changed} of {suggested} plans"
    if i.info.get("named_hours") == 0:
        return "{hours} hours, but no money"
    if i.m.before_after > 0 and i.m.without >= 0.6 * i.m.before_after:
        return "sites without it improved too"
    if i.value <= 0:
        return "costs more than it saves"
    return "too small beside the best"


def filled(i: Idea, template: str) -> str:
    return template.format(**figures(i.id))


def total(chosen: list[str]) -> tuple[float, float, float]:
    """Supported value of the chosen ideas with its range. A pilot that cannot tell adds nothing."""
    ideas = run()
    known = [ideas[k] for k in chosen if ideas[k].value is not None]
    if not known:
        return 0.0, 0.0, 0.0
    low, high = np.quantile(sum(i.draws for i in known), [0.025, 0.975])
    return sum(i.value for i in known), float(low), float(high)


def sentence(chosen: list[str]) -> str:
    ideas = run()
    if len(chosen) < 3:
        return f"You have ticked {len(chosen)}. Tick {3 - len(chosen)} more to compare."
    promised = sum(ideas[k].promised for k in chosen)
    best = best_three(ideas.values())
    return (f"Your three were promised at {dollars(promised)} a year. Their pilots support "
            f"{dollars(total(chosen)[0])}. The best three support {dollars(total(best)[0])}.")


def notes(chosen: list[str]) -> list[str]:
    ideas = run()
    out = [f"{ideas[k].name} counts as nothing here: its pilot cannot tell." for k in chosen
           if ideas[k].value is None]
    ranked = sorted((i for i in ideas.values() if i.value is not None), key=lambda i: -i.value)
    third, fourth = ranked[2], ranked[3]
    if fourth.top_share >= third.top_share - CLOSE:
        out.append(f"Third and fourth place are too close to call: {third.name} or {fourth.name}.")
    return out


def _joined(keys: list[str]) -> str:
    return " and ".join(run()[k].short for k in keys)


def swap_line(was: list[str], now: list[str]) -> str:
    if len(was) != 3 or len(now) != 3:
        return ""
    added = [k for k in now if k not in was]
    removed = [k for k in was if k not in now]
    if not added:
        return ""
    gain = total(now)[0] - total(was)[0]
    verb = "adds" if gain >= 0 else "takes away"
    return f"Taking {_joined(added)} in place of {_joined(removed)} {verb} {dollars(abs(gain))} a year."


def view(chosen: list[str], was: list[str]) -> dict:
    ideas = run()
    rows = []
    for i in ideas.values():
        f = figures(i.id)
        hours = None
        if i.hours is not None:
            counted = min(max(i.hours, 0), i.named_hours)
            hours = (f"{f['hours']} hours a year. None of them is money."
                     if not i.named_hours else
                     f"{f['hours']} hours a year; money for {number(counted)} of them: {i.named}.")
        rows.append({
            "id": i.id, "name": i.name, "does": i.does, "division": i.division, "owner": i.owner,
            "note": i.info.get("note", ""), "measure": i.measure, "unit": i.unit,
            "volume": f"{i.volume:,} {i.volume_label}", "worth": f"${i.worth:,} is the {i.worth_label}",
            "agreed_by": i.agreed_by, "verdict": i.verdict, "reason": filled(i, reason(i)),
            "promised": i.promised, "value": i.value, "low": i.low, "high": i.high,
            "can_tell": i.m.can_tell, "hours": hours, "figures": f,
        })
    return {"ideas": rows, "chosen": chosen, "sentence": sentence(chosen), "notes": notes(chosen),
            "swap": swap_line(was, chosen), "best": best_three(ideas.values())}


def start() -> list[str]:
    """The three biggest promises."""
    return [i.id for i in sorted(run().values(), key=lambda i: -i.promised)[:3]]
