"""Turns results into the sentences and numbers the page shows."""

from .fixes import Fix
from .judge import Facts
from .planner import Choice, Plan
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


def tally(outcomes: list[Outcome] | tuple[Outcome, ...]) -> dict:
    kept = [o for o in outcomes if o.verdict == "kept"]
    never = [o.promise.name for o in outcomes if o.verdict == "never"]
    return {
        "kept": len(kept),
        "total": len(outcomes),
        "usd_kept": money(sum(o.promise.contract_usd_per_year for o in kept)),
        "usd_total": money(sum(o.promise.contract_usd_per_year for o in outcomes)),
        "never": never,
    }


def _who(step: Step) -> str:
    if step.person:
        return f"Person {step.person}"
    return "Whoever decides" if step.key == "decide" else "Nobody"


def check(result: Result) -> dict:
    given = result.settings
    return {
        "lost": given.lost_region,
        "recovery": given.recovery_region,
        "people": result.people,
        "engineer_days": given.budget.engineer_days,
        "usd_per_month": given.budget.usd_per_month,
        "people_in_file": given.people_on_shift,
        "tally": tally(result.promises),
        "promises": [promise(o, result) for o in result.promises],
        "steps": [
            {
                "title": s.title,
                "from": span(s.start),
                "start": s.start,
                "end": s.end,
                "until": span(s.end),
                "who": _who(s),
                "hands": s.hands,
                "estimate": s.estimate,
                "why": s.why,
            }
            for s in result.steps
        ],
        "notes": result.facts.notes,
    }


def _changes(now: Choice, then: Choice) -> list[str]:
    said = []
    for a, b in zip(now.outcomes, then.outcomes, strict=True):
        if a.verdict != b.verdict and (a.verdict == "kept" or b.verdict == "never"):
            said.append(f"{b.promise.name}: {sentence(b)}")
    return said


def plan(found: Plan, fixes: list[Fix], measured: dict[str, Choice], budget: tuple[float, float], region: str) -> dict:
    best = found.best
    ids = {f.id for f in best.fixes}
    groups = {f.group: f for f in best.fixes}
    left = []
    for fix in fixes:
        if fix.id in ids:
            continue
        with_it = measured[fix.id]
        if with_it.value > best.value:
            over = []
            if with_it.days > budget[0]:
                over.append(days(with_it.days - budget[0]))
            if with_it.usd > budget[1]:
                over.append(f"{money(with_it.usd - budget[1])} a month")
            better = _gained(best, with_it)
            why = f"Would keep {names(better)}, but is {' and '.join(over)} over budget." if better else ""
            why = why or f"Would save data that is lost now, but is {' and '.join(over)} over budget."
        elif fix.group in groups:
            why = f"The plan already covers this with: {groups[fix.group].title}."
        else:
            why = "On top of this plan it keeps no further promise."
        left.append({"title": fix.title, "days": fix.days, "usd": money(fix.usd), "why": why})
    return {
        "funded": [
            {
                "id": f.id,
                "title": f.title,
                "days": f.days,
                "usd": money(f.usd),
                "by_hand": f.by_hand,
                "without": _changes(best, found.without[f.id]),
            }
            for f in best.fixes
        ],
        "left": left,
        "days": best.days,
        "usd": money(best.usd),
        "outcomes": [short(o) for o in best.outcomes],
        "tally": tally(best.outcomes),
        "advice": _advice(found, budget),
        "exact": found.exact,
        "tried": found.tried,
        "note": note(found, region),
    }


def _gained(now: Choice, then: Choice) -> list[str]:
    return [
        b.promise.name
        for a, b in zip(now.outcomes, then.outcomes, strict=True)
        if b.verdict == "kept" and a.verdict != "kept"
    ]


def _advice(found: Plan, budget: tuple[float, float]) -> list[str]:
    best, said = found.best, []
    if found.next_up:
        up = found.next_up
        gives = f"{len([o for o in up.outcomes if o.verdict == 'kept'])} of {len(up.outcomes)} promises hold"
        kept = sum(o.promise.contract_usd_per_year for o in up.outcomes if o.verdict == "kept")
        said.append(
            f"The next step up costs {days(up.days)} and {money(up.usd)} a month in all. With it {gives},"
            f" worth {money(kept)} a year."
        )
    every = found.everything
    broken = [o.promise.name for o in every.outcomes if o.verdict != "kept"]
    if broken:
        said.append(f"No ready-made change keeps {names(broken)}. That needs a person, or another promise.")
    elif best.value != every.value:
        said.append(f"Every promise holds for {days(every.days)} and {money(every.usd)} a month.")
    helped = _gained(best, found.more_people)
    if helped:
        said.append(f"One more person on shift would also keep {names(helped)}.")
    elif any(o.verdict != "kept" for o in best.outcomes):
        said.append("One more person on shift would keep no further promise.")
    return said


def note(found: Plan, region: str) -> str:
    now, then = found.now, found.best
    a, b = tally(now.outcomes), tally(then.outcomes)
    today = f"If we lost {region} today, we would keep {a['kept']} of {a['total']} recovery promises"
    lines = [f"{today} ({a['usd_kept']} of {a['usd_total']} in yearly contracts)."]
    if a["never"]:
        lines.append(f"The data behind {names(a['never'])} would be gone for good.")
    if then.fixes:
        lines.append(
            f"We ask for {days(then.days)} and {money(then.usd)} a month."
            f" After that we keep {b['kept']} of {b['total']} ({b['usd_kept']})."
        )
    open_now = [o for o in then.outcomes if o.verdict != "kept"]
    if open_now:
        lines.append("Still open, and not to be promised in a new contract:")
        lines += [f"- {o.promise.name}: {sentence(o)}" for o in open_now]
    conditions = sorted({c for o in then.outcomes if o.verdict == "kept" for c in o.conditions})
    estimates = sorted({e for o in then.outcomes if o.verdict == "kept" for e in o.estimates})
    if conditions:
        lines.append(f"This counts on work done once by hand: {'; '.join(conditions)}.")
    if estimates:
        lines.append(f"Never timed in a drill, so still a guess: {names(estimates)}.")
    return "\n".join(lines)
