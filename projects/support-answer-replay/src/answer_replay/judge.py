"""Turns replays into one verdict per answer, and finds a repair that the replay code confirms."""
import re

from pydantic import BaseModel

from .answers import parse, write
from .models import Answer, AppMap, Judgement, Run, Step, describe, same_words
from .replay import replay
from .search import LIMIT, find_route

FILLER = {"the", "a", "an", "my", "your", "to", "of", "for", "over", "with", "us", "and", "on", "in"}


def words(label: str) -> set[str]:
    return set(re.findall(r"[\w-]+", same_words(label))) - FILLER


def words_only(a: Answer, m: AppMap) -> list[str]:
    """The check many teams run: is every control name in the answer still somewhere in the app?

    Returns the names that are missing. An empty list is a pass.
    """
    labels = {same_words(c.label) for s in m.screens.values() for c in s.controls}
    return [c for c in a.controls() if same_words(c) not in labels]


def only_wording(old: list[str], new: list[str]) -> bool:
    """Same number of steps, and each one that differs still shares at least half of its words."""
    if len(old) != len(new):
        return False
    for x, y in zip(old, new, strict=True):
        a, b = words(x), words(y)
        if same_words(x) != same_words(y) and (not a & b or 2 * len(a & b) < len(a | b)):
            return False
    return True


def judge(a: Answer, m: AppMap, limit: int = LIMIT, pictures: bool = False) -> Judgement:
    runs, visited = [], 0
    for facts in m.combinations():
        run = replay(a, m, facts, pictures)
        if run.outcome == "stopped":
            route = find_route(a, m, facts, limit)
            visited += route.states_visited
            if route.found is None:
                run.verdict = "not-checked"
                run.reason += f" The search stopped at its limit of {limit} states."
            elif not route.found:
                run.verdict = "not-possible"
                run.reason += " No route in this map."
            else:
                run.verdict = "new-wording" if only_wording(a.controls(), route.controls) else "new-route"
        else:
            run.verdict = {"reached": "works", "elsewhere": "wrong-result", "vacuous": "not-checked"}[run.outcome]
        runs.append(run)
    kinds = {r.verdict for r in runs}
    if len(kinds) == 1:
        why = f"Reached {a.goal} for every customer." if kinds == {"works"} else runs[0].reason
        return Judgement(answer=a.id, title=a.title, verdict=runs[0].verdict, explanation=why, runs=runs,
                         states_visited=visited)
    facts = deciding_facts(runs)
    label = " and ".join(m.facts[f].label for f in facts)
    parts = "; ".join(f"{describe({f: r.facts[f] for f in facts})}: {r.verdict.replace('-', ' ')}"
                      for r in {tuple(r.facts[f] for f in facts): r for r in runs}.values())
    return Judgement(answer=a.id, title=a.title, verdict="depends-on", depends_on=facts, runs=runs,
                     explanation=f"Depends on the {label}. {parts}.", states_visited=visited)


def deciding_facts(runs: list[Run]) -> list[str]:
    """A fact decides if changing it alone changes the verdict for some customer."""
    def differ(name: str) -> bool:
        rest = {}
        for r in runs:
            key = tuple(v for k, v in r.facts.items() if k != name)
            rest.setdefault(key, set()).add(r.verdict)
        return any(len(v) > 1 for v in rest.values())
    return [f for f in runs[0].facts if differ(f)]


def template(a: Answer, m: AppMap, controls: list[str]) -> list[str]:
    """Wording for a route: the old sentence where the control is in the old answer, a plain one otherwise."""
    old = {same_words(s.control): s.text for s in a.steps if s.control and s.text.count("**") == 2}
    kinds = {}
    for s in m.screens.values():
        for c in s.controls:
            kinds.setdefault(same_words(c.label), c)
    if only_wording(a.controls(), controls) and all(s.text.count("**") == 2 for s in a.steps if s.control):
        texts = [s.text for s in a.steps if s.control]
        return [re.sub(r"\*\*.+?\*\*", lambda _, n=n: f"**{n}**", t) for t, n in zip(texts, controls, strict=True)]
    lines = []
    for name in controls:
        c = kinds[same_words(name)]
        plain = f"Tap **{name}**." if c.kind != "switch" else f"Tap the switch **{name}**."
        lines.append(old.get(same_words(name), plain))
    return lines


class Refused(BaseModel):
    """A shorter route that the search was not allowed to take."""
    controls: list[str]
    would_change: list[str]


class Repair(BaseModel):
    status: str
    answer: Answer | None = None
    controls: list[str] = []
    runs: list[Run] = []
    states_visited: int = 0
    refused: Refused | None = None
    dropped_notes: list[str] = []
    message: str = ""


def rewritten(a: Answer, build: str, lines: list[str]) -> Answer:
    steps = [Step(number=n, text=t) for n, t in enumerate(lines, 1)]
    # Through Markdown and back: what gets replayed is the text a person will read, not the route behind it.
    return parse(write(a.model_copy(update={"steps": steps, "verified_on": build})))


def draft(a: Answer, m: AppMap, limit: int = LIMIT) -> Repair:
    """The route that reaches the goal for most kinds of customer, still without anybody having walked it."""
    routes, visited, unsure = [], 0, False
    for facts in m.combinations():
        r = find_route(a, m, facts, limit)
        visited += r.states_visited
        unsure |= r.found is None
        if r.found and r.controls and r.controls not in routes:
            routes.append(r.controls)
    if not routes:
        return Repair(status="not_checked" if unsure else "no_route", states_visited=visited,
                      message=f"Not checked: the search stopped at its limit of {limit} states." if unsure
                      else "No route in this map.")

    def covers(controls: list[str]) -> int:
        trial = rewritten(a, m.build, template(a, m, controls))
        return sum(replay(trial, m, f).outcome == "reached" for f in m.combinations())
    best = max(routes, key=covers)
    if [same_words(c) for c in best] == [same_words(c) for c in a.controls()]:
        return Repair(status="not_checked" if unsure else "no_route", states_visited=visited,
                      message="The steps are already right for some customers. No route in this map covers more."
                      if not unsure else f"Not checked: the search stopped at its limit of {limit} states.")
    return Repair(status="drafted", controls=best, states_visited=visited, refused=shorter(a, m, best, limit),
                  dropped_notes=[s.text for s in a.steps if not s.control])


def shorter(a: Answer, m: AppMap, chosen: list[str], limit: int) -> Refused | None:
    for facts in m.combinations():
        r = find_route(a, m, facts, limit, anything_goes=True)
        if r.found and len(r.controls) < len(chosen):
            run = replay(rewritten(a, m.build, template(a, m, r.controls)), m, facts)
            if run.changed_outside:
                return Refused(controls=r.controls, would_change=run.changed_outside)
    return None


def walk(repair: Repair, a: Answer, m: AppMap, lines: list[str], pictures: bool = False, limit: int = LIMIT) -> Repair:
    """Carry the finished text out. A repair that does not arrive is withdrawn, whatever the search said."""
    text = rewritten(a, m.build, lines)
    runs = judge(text, m, limit, pictures).runs
    if not any(r.outcome == "reached" for r in runs) or any(r.outcome == "elsewhere" for r in runs):
        return repair.model_copy(update={"status": "not_checked", "runs": runs,
                                         "message": "Not checked: the drafted steps did not survive the replay."})
    missing = [describe(r.facts) for r in runs if r.outcome != "reached"]
    return repair.model_copy(update={
        "status": "walked", "answer": text, "runs": runs,
        "message": f"Does not cover: {'; '.join(missing)}." if missing else "Reaches the goal for every customer."})


def repair(a: Answer, m: AppMap, limit: int = LIMIT, pictures: bool = False) -> Repair:
    found = draft(a, m, limit)
    return walk(found, a, m, template(a, m, found.controls), pictures, limit) if found.status == "drafted" else found
