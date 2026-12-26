"""The paragraph for the board, written from the numbers and nothing else."""

from .plan import Settings


def usd(v: float) -> str:
    return f"${v / 1e6:.2f}m" if v >= 999_500 else f"${round(v / 1000):,}k" if v >= 1000 else f"${v:.0f}"


def day(d) -> str:
    return f"{d.day} {d:%b %Y}"


def pct(p: float) -> str:
    if 0 < p < 0.01:
        return "under 1%"
    if 0.99 < p < 1:
        return "over 99%"
    return f"{round(p * 100)}%"


def failures(n: int) -> str:
    return f"{n} failure{'' if n == 1 else 's'}"


def brief(rows, chosen: dict, planned: dict, ask: dict | None, s: Settings) -> list[str]:
    failing = [r for r in rows if r[3]]
    past = sum(len(r[3]) for r in failing)
    asking = sum(1 for c in chosen["contracts"] if c.at_risk > 0)
    out = [
        f"Our security report for {day(chosen['start'])} to {day(chosen['end'])} has a "
        f"{pct(chosen['qualified'])} chance of coming back qualified, "
        "which means the auditor states that a control did not work. "
        f"{usd(chosen['at_risk'])} of yearly contracts is exposed, across {asking} "
        f"customer{'s' if asking != 1 else ''}."
    ]
    if past:
        text = (
            f"{failures(past)} against our own rules {'are' if past != 1 else 'is'} already on record for that period "
            "and cannot be repaired. "
            "We tell the auditor about each of them. The chance above covers the sample alone, so it can be higher."
        )
        serious = [r for r in failing if r[0].qualifies]
        if serious:
            worst = max(serious, key=lambda r: r[6].fails)
            more = f", and {worst[4]} more expected before it ends" if worst[4] else ""
            text += f' Most likely to cost us the opinion: "{worst[0].name}", with {len(worst[3])} so far{more}.'
        out.append(text)
    else:
        out.append("No record in that period breaks our own rules so far.")
    if chosen["fixes"]:
        out.append(
            f"We ask for {chosen['days']:g} engineering days now. Against changing nothing, that and the chosen period "
            f"move the exposure from {usd(planned['at_risk'])} to {usd(chosen['at_risk'])}."
        )
    if chosen["gap"]:
        named = f" that names the {failures(chosen['left_out'])} on record in those days" if chosen["left_out"] else ""
        out.append(
            f"The report would leave {chosen['gap']} days uncovered since the last one. "
            f"We would bridge them with a signed letter{named}."
        )
    if ask:
        out.append(
            f"A conversation can lower this further: if {ask['customer']} accepts a letter for {ask['gap']} days "
            f"without a report, the best plan leaves {usd(ask['at_risk'])} exposed."
        )
    return out
