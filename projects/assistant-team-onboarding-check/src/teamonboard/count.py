"""The 60 hand-answered requests, run live, and what the request alone would have shown."""
from .plan import check_setting
from .reading import read_request
from .rights import all_rights
from .world import Case, World

HELD = {"privacy", "security", "owner"}


def _change(world: World, step: str) -> None:
    kind, *args = step.split(":")
    if kind == "default":
        world.workspace[args[0]] = True
    elif kind == "direct":
        world.people[f"{args[0]}:{args[1]}"].direct_roles.append(args[2])
    elif kind == "lockdown":
        world.people[f"{args[0]}:{args[1]}"].direct_roles.append("lockdown")
    elif kind == "join":
        world.groups[args[2]].members.add(f"{args[0]}:{args[1]}")
    else:
        raise ValueError(step)


def seen_in_request(world: World, case: Case) -> bool:
    """Could the words and papers of the request alone have held it: no owner's yes, or patients named."""
    info = world.capabilities.get(case.setting)
    return case.mentions_patients or bool(info and info.owner and not case.owner_yes)


def count_cases(world: World, cases: list[Case]) -> dict:
    rows = []
    for case in cases:
        trial = world.copy_()
        for step in case.then:
            _change(trial, step)
        if case.setting == "vague":
            got, name = ("ask" if read_request(case.text).unclear else "on"), case.text
        else:
            line = check_setting(trial, case.team, case.setting, case.given, case.owner_yes, all_rights(trial))
            got, name = line.verdict, line.name
        hidden = case.expect in HELD and got in HELD and not seen_in_request(trial, case)
        rows.append({
            "id": case.id, "team": trial.teams[case.team].name, "setting": name, "given": case.given,
            "expect": case.expect, "got": got, "hidden": hidden,
        })
    return {
        "total": len(rows),
        "should_hold": sum(r["expect"] in HELD for r in rows),
        "rightly_held": sum(r["expect"] in HELD and r["got"] in HELD for r in rows),
        "let_through": sum(r["expect"] in HELD and r["got"] == "on" for r in rows),
        "held_without_need": sum(r["expect"] == "on" and r["got"] in HELD for r in rows),
        "only_after_adding_up": sum(r["hidden"] for r in rows),
        "wrong": sum(r["expect"] != r["got"] for r in rows),
        "cases": rows,
    }
