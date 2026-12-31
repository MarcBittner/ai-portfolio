"""Turns results into the sentences and numbers the page shows."""

from .judge import Facts
from .schedule import Step
from .verdict import Outcome, Result

SNIPPET_LINES = 26
LABELS = {
    "kept": "Kept",
    "late": "Back too late",
    "stale": "Loses too much data",
    "late and stale": "Late, and loses too much",
    "unknown": "Cannot be told",
    "never": "Never comes back",
}


def span(minutes: int) -> str:
    if minutes >= 2880:
        days, rest = divmod(minutes, 1440)
        return f"{days} days" + (f" {rest // 60} h" if rest >= 60 else "")
    hours, rest = divmod(minutes, 60)
    return " ".join(p for p in (f"{hours} h" if hours else "", f"{rest} min" if rest or not hours else "") if p)


def money(usd: float) -> str:
    if usd >= 1e6:
        return f"${usd / 1e6:.1f}M"
    return f"${usd:,.0f}"


def days(number: float) -> str:
    return f"{number:g} engineer-day{'' if number == 1 else 's'}"


def names(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}" if items else "none"


def sentence(outcome: Outcome) -> str:
    promise = outcome.promise
    if outcome.verdict == "never":
        return f"The data in {names(outcome.stores)} exists only in the lost region."
    back = f"Back after {span(outcome.minutes)}, promised {span(promise.back_within)}."
    loss = f"Loses up to {span(outcome.loss)} of data, promised {span(promise.lose_at_most)}."
    if outcome.verdict == "unknown":
        what = names(outcome.stores) if outcome.stores else "the DNS change while its control region is down"
        return f"Not called kept: nobody can tell from these files what happens to {what}."
    if outcome.unknown:
        rest = f"What happens to {names(outcome.unknown)} cannot be told from these files."
        lost = f" Loses {_known(outcome.loss, outcome)}, promised {span(promise.lose_at_most)}." if outcome.loss else ""
        return f"Back after {_known(outcome.minutes, outcome)}, promised {span(promise.back_within)}.{lost} {rest}"
    return f"{back} {loss}"


def _known(minutes: int, outcome: Outcome) -> str:
    """A store that cannot be judged can only add to a time or a loss."""
    if not outcome.unknown:
        return span(minutes)
    return f"{span(minutes)} or more" if minutes else "not known"


def _evidence(text: str, file: str, line: int, source: str) -> dict:
    found = {"text": text, "file": file, "line": line, "code": ""}
    if line:
        lines = source.split("\n")[line - 1 :]
        depth, taken = 0, []
        for item in lines[:SNIPPET_LINES]:
            taken.append(item)
            depth += item.count("{") - item.count("}")
            if file != "main.tf":
                if len(taken) > 6:
                    break
            elif depth <= 0:
                break
        found["code"] = "\n".join(taken)
    return found


def _step_evidence(step: Step, facts: Facts, result: Result) -> dict | None:
    kind, _, name = step.key.partition(" ")
    if kind == "store" and name in facts.stores:
        return _evidence(step.why, "main.tf", facts.stores[name].line, result.estate.text)
    text, line = facts.why.get(step.key, ("", 0))
    file = "manifests.yaml" if kind == "edit" else "main.tf"
    source = result.cluster.text if kind == "edit" else result.estate.text
    return _evidence(text, file, line, source) if text else None


def road(outcome: Outcome, steps: dict[str, Step]) -> list[Step]:
    """The steps that decide the time, from the last one back to the first."""
    key = max(outcome.ends, key=lambda k: steps[k].end)
    found = []
    while key:
        found.append(steps[key])
        key = steps[key].held_by
    return found[::-1]


def promise(outcome: Outcome, result: Result) -> dict:
    steps = {s.key: s for s in result.steps}
    facts = result.facts
    causes = []
    if outcome.verdict != "kept":
        for name in outcome.stores:
            store = facts.stores[name]
            text = f"{name}: {store.reason}"
            if store.state == "copied":
                text += f" In the worst case {span(store.loss)} of data is missing."
            causes.append(_evidence(text, "main.tf", store.line, result.estate.text))
    path = road(outcome, steps) if outcome.minutes is not None else []
    chain = [
        {
            "title": s.title,
            "start": s.start,
            "end": s.end,
            "from": span(s.start),
            "took": span(s.end - s.start),
            "estimate": s.estimate,
            "evidence": _step_evidence(s, facts, result),
        }
        for s in path
    ]
    return {
        **short(outcome),
        "services": outcome.promise.services,
        "causes": causes,
        "chain": chain,
        "conditions": outcome.conditions,
        "estimates": outcome.estimates,
    }


def short(outcome: Outcome) -> dict:
    given = outcome.promise
    return {
        "name": given.name,
        "verdict": outcome.verdict,
        "label": LABELS[outcome.verdict],
        "sentence": sentence(outcome),
        "minutes": outcome.minutes,
        "back": "never" if outcome.minutes is None else _known(outcome.minutes, outcome),
        "back_within": given.back_within,
        "promised": span(given.back_within),
        "loss": "all of it" if outcome.verdict == "never" else _known(outcome.loss, outcome),
        "lose_at_most": span(given.lose_at_most),
        "usd": money(given.contract_usd_per_year),
    }
