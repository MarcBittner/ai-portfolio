"""Carries an answer out on a map. Plain code with no model, so the same input gives the same verdict twice."""
from .models import Answer, AppMap, Control, Frame, Goal, Run, Shown, describe, same_words


def visible(m: AppMap, screen: str, values: dict[str, str], facts: dict[str, str]) -> list[Control]:
    now = {**values, **facts}
    return [c for c in m.screens[screen].controls if all(now.get(k) == v for k, v in c.when.items())]


def frame(m: AppMap, screen: str, values: dict[str, str], facts: dict[str, str], tapped: Control | None = None,
          step: int | None = None, notice: str | None = None) -> Frame:
    controls = visible(m, screen, values, facts)
    return Frame(screen=screen, title=m.screens[screen].title, step=step, notice=notice,
                 tapped=next((i for i, c in enumerate(controls) if c is tapped), None),
                 controls=[Shown(label=c.label, kind=c.kind, value=values[c.toggles] if c.toggles else None)
                           for c in controls])


def reading(goal: Goal, m: AppMap, screen: str, values: dict[str, str]) -> tuple[bool, str]:
    if goal.kind == "screen":
        return screen == goal.name, screen
    if goal.name not in m.state:
        return False, "no such value in this build"
    return values[goal.name] == goal.value, values[goal.name]


def at_end(goal: Goal, got: str) -> str:
    return f"on screen {got}" if goal.kind == "screen" else f"with {goal.name} = {got}"


def replay(a: Answer, m: AppMap, facts: dict[str, str], pictures: bool = False) -> Run:
    """The verdict comes from where the answer ends, never from its words."""
    start = {k: v.start for k, v in m.state.items()}
    screen, values, shots = m.start, dict(start), []
    done, now = reading(a.goal, m, screen, values)

    def end(outcome: str, reason: str, stopped: int | None = None) -> Run:
        _, got = reading(a.goal, m, screen, values)
        return Run(facts=facts, outcome=outcome, wanted=str(a.goal), got=got, reason=reason, stopped_at=stopped,
                   changed_outside=outside(), frames=shots)

    def outside() -> list[str]:
        allowed = {a.goal.name if a.goal.kind == "state" else "", *a.may_change}
        return [f"{k} = {v}" for k, v in values.items() if v != start[k] and k not in allowed]

    if done:
        return end("vacuous", f"The goal is already true before the first step ({now}), so a replay proves nothing.")
    notice = None
    for position, step in enumerate(a.steps):
        if step.control is None:
            continue
        shown = visible(m, screen, values, facts)
        named = [c for c in shown if same_words(c.label) == same_words(step.control)]
        hits = [c for c in named if c.kind != "text"]
        if len(hits) != 1:
            if pictures:
                shots.append(frame(m, screen, values, facts, step=step.number, notice=notice))
            title = m.screens[screen].title
            why = (f"has {len(hits)} controls called “{step.control}”" if hits else
                   f"shows “{step.control}” as text only" if named else f"has no control called “{step.control}”")
            return end("stopped", f"Step {step.number}: the screen “{title}” {why}.", position)
        c = hits[0]
        if pictures:
            shots.append(frame(m, screen, values, facts, c, step.number, notice))
        values.update(c.sets)
        if c.toggles:
            low, high = m.state[c.toggles].values
            values[c.toggles] = high if values[c.toggles] == low else low
        screen, notice = c.leads_to or screen, c.notice
    if pictures:
        shots.append(frame(m, screen, values, facts, notice=notice))
    reached, got = reading(a.goal, m, screen, values)
    if not reached:
        return end("elsewhere", f"Every step was carried out, but it ended {at_end(a.goal, got)}, not {a.goal}.")
    if extra := outside():
        return end("elsewhere", f"The goal was reached, but it also changed {', '.join(extra)}.")
    return end("reached", f"Reached {a.goal} for {describe(facts)}.")
