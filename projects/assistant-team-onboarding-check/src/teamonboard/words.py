"""A plan in plain words."""
from .plan import GIVEN, Line, Plan, count, verb
from .world import Request, World


def _approvers(world: World, line: Line) -> list[str]:
    owner = world.capabilities[line.setting].owner
    return [owner if a == "owner" else world.approvers[a] for a in line.approvers]


def _label(line: Line) -> str:
    if line.state == "waiting":
        return f"On for {line.on_for}, waiting for {line.held_for}" if line.on_for else "Waiting"
    if line.state == "off":
        return "Off"
    if line.already:
        return "Already on"
    return f"On for {line.on_for}, waiting for {line.held_for}" if line.held_for else "On"


def _holders(line: Line) -> str:
    n = line.breaking_in_team
    return (f"{n} of the {line.team_size} may open patient files through another role."
            if n else "")


def _reason(world: World, line: Line) -> str:
    if line.already:
        text = f"The team already has it ({line.on_for} of {line.team_size}). Nothing to change."
    elif line.state == "off":
        text = "Nobody in the team can get it: lockdown."
    else:
        parts = []
        rules = [r for r in world.rules if r.id in line.rule_ids]
        if rules:
            parts.append("This made-up hospital's rule: " + "; ".join(r.text for r in rules) + ".")
            if any(r.and_ == "patient_files" for r in rules):
                parts.append(_holders(line))
            else:
                parts.append(f"{count(line.breaking_in_team)} in the team would have both.")
        if line.breaking_outside:
            too = " too" if line.breaking_in_team else ""
            parts.append(f"{count(line.breaking_outside)} in other teams would break a rule{too}.")
        if line.would_reach:
            parts.append(f"The shared role would also hand it to {count(line.would_reach)} in "
                         f"{count(line.would_reach_teams, 'other team', 'other teams')} that did not ask.")
        if line.state == "waiting" and line.on_for:
            parts.append(f"{line.on_for} already have it.")
        if line.state == "on" and line.held_for:
            parts.append(f"The other {line.on_for} get it.")
        if not parts:
            parts.append("Nobody breaks a rule, and nobody outside the team gains it.")
        text = " ".join(p for p in parts if p)
    if line.lockdown:
        text += f" {count(line.lockdown)} in lockdown cannot get it."
    return text


def _standout(world: World, line: Line) -> str:
    lead = "The task that starts by itself" if line.setting == "event_task" else line.name
    held = "is held" if line.state == "waiting" and not line.on_for else f"is held for {line.held_for}"
    rules = [r for r in world.rules if r.id in line.rule_ids]
    if line.setting == "event_task" and rules:
        why = "for this made-up hospital it may not run where patient information is used."
    elif rules:
        why = f"for this made-up hospital, {rules[0].text}."
    elif line.would_reach:
        why = f"the shared role would hand it to {count(line.would_reach)} who did not ask."
    else:
        why = "the owner of the connected system has not said yes."
    who = _holders(line) if any(r.and_ == "patient_files" for r in rules) else ""
    if not line.breaking_in_team and line.breaking_outside:
        who = f"{count(line.breaking_outside)} in other teams would have both."
    return " ".join(p for p in [f"{lead} {held}: {why}", who, f"Goes to {' and '.join(_approvers(world, line))}."] if p)


def _sentence(plan: Plan) -> str:
    what = "what could be read from the request" if plan.questions else "everything they asked for"
    text = (f"{count(plan.get_all)} {verb(plan.get_all, 'gets', 'get')} {what} today, "
            f"{plan.waiting} {verb(plan.waiting, 'waits', 'wait')}, ")
    if plan.locked_out:
        text += f"{plan.locked_out} cannot get part of it (lockdown), "
    text += ("nobody outside the team gains anything." if not plan.outsiders
             else f"{count(plan.outsiders)} outside the team gain something.")
    reach = max((x.would_reach for x in plan.lines), default=0)
    if reach:
        teams = max(x.would_reach_teams for x in plan.lines)
        text += f" Changing the shared role would have reached {count(reach)} in {count(teams, 'other team', 'other teams')}, so it is held."
    return text


def why_not(plan: Plan) -> str:
    if any(x.state == "waiting" for x in plan.lines):
        return "Nothing can be switched on yet: what is new here is waiting for a yes."
    return "Nothing to switch on: the team already has all that could be read."


def _onboarding(world: World, plan: Plan, lines: list[dict]) -> dict:
    size = len(world.members(plan.team))
    can, cannot, ask = [], [], []
    for line, shown in zip(plan.lines, lines):
        if line.state == "on":
            who = "" if line.on_for == size else f" ({line.on_for} of {size})"
            can.append(line.name + who)
        if line.held_for or line.lockdown or line.state != "on":
            cannot.append(f"{line.name}: {shown['reason']}")
        if line.held_for:
            ask += [a for a in shown["approvers"] if a not in ask]
    ask.append("the person who runs the assistant, for anything else")
    return {"team": world.teams[plan.team].name, "can": can, "cannot": cannot + plan.questions, "ask": ask}


def _group_note(world: World, plan: Plan) -> str:
    groups = [op for op in plan.ops if op.kind == "group" and op.group not in world.groups]
    if not groups:
        return ""
    return (f"The team's group is filled by the personnel system, so nobody can be taken out of it by hand. "
            f"The change makes a second group of {len(groups[0].members)}, which somebody must keep up to date.")


def _preview(world: World, plan: Plan) -> list[str]:
    from .changes import apply_op

    trial = world.copy_()
    return [done[1] for done in (apply_op(trial, op) for op in plan.ops) if done]


def show(world: World, request: Request, plan: Plan, given: str) -> dict:
    lines = [
        {"setting": x.setting, "name": x.name, "state": x.state, "label": _label(x), "reason": _reason(world, x),
         "approvers": _approvers(world, x) if x.held_for else [], "held": bool(x.held_for),
         "standout": x is plan.standout}
        for x in plan.lines
    ]
    preview = _preview(world, plan)
    return {
        "team": world.teams[plan.team].name, "given": GIVEN[given], "lines": lines, "questions": plan.questions,
        "standout": _standout(world, plan.standout) if plan.standout else "",
        "sentence": _sentence(plan), "get_all": plan.get_all, "waiting": plan.waiting,
        "can_switch_on": bool(preview), "why_not": "" if preview else why_not(plan),
        "preview": preview, "group_note": _group_note(world, plan),
        "onboarding": _onboarding(world, plan, lines),
    }
