"""Work out one team's request: try each setting, look at every person before and after, then decide."""
from dataclasses import dataclass, field

from .changes import Op, apply_op
from .reading import read_request
from .rights import all_rights, locked
from .world import Request, World

GIVEN = {
    "own_without": "A role of its own, without the people who may open patient files",
    "own": "A role of its own for this team",
    "shared": "Change the role the team shares with others",
}
PRIORITY = ["privacy", "security", "owner"]


def breaks(world: World, rights: frozenset[str]) -> set[str]:
    return {r.id for r in world.rules if r.with_ in rights and r.and_ in rights}


def count(n: int, one: str = "person", many: str = "people") -> str:
    return f"{n} {one if n == 1 else many}"


def verb(n: int, one: str, many: str) -> str:
    return one if n == 1 else many


@dataclass
class Line:
    setting: str
    name: str
    state: str  # on, off or waiting
    team_size: int
    on_for: int = 0
    held_for: int = 0
    lockdown: int = 0
    already: bool = False
    approvers: list[str] = field(default_factory=list)
    would_reach: int = 0
    would_reach_teams: int = 0
    rule_ids: list[str] = field(default_factory=list)
    breaking_in_team: int = 0
    breaking_outside: int = 0
    ops: list[Op] = field(default_factory=list)

    @property
    def verdict(self) -> str:
        if self.state == "on":
            return "on"
        return next((a for a in PRIORITY if a in self.approvers), "off")


@dataclass
class Plan:
    team: str
    request: str
    lines: list[Line]
    questions: list[str]
    ops: list[Op]
    standout: Line | None
    get_all: int
    waiting: int
    locked_out: int
    outsiders: int

    def line(self, setting: str) -> Line:
        return next(x for x in self.lines if x.setting == setting)


def _ops(world: World, team: str, cap: str, given: str, without: set[str]) -> list[Op]:
    name = world.teams[team].name
    if given == "shared":
        return [Op("set", role=world.teams[team].shared_role, cap=cap, new=True)]
    if not without:
        role, group, members = f"extra_{team}", team, None
        role_name = f"{name} extras"
    else:
        tag = "_".join(sorted(p.split(":")[1] for p in without))
        role, group = f"extra_{team}_without_{tag}", f"{team}_without_{tag}"
        members = set(world.members(team)) - without
        role_name = f"{name} extras, not for patient-file holders"
    ops = [Op("role", role=role, name=role_name)]
    if members is not None:
        ops.append(Op("group", group=group, name=f"{name} without patient-file holders", members=members))
    ops += [Op("assign", role=role, group=group), Op("set", role=role, cap=cap, new=True)]
    return ops


def _try(world: World, ops: list[Op]) -> World:
    trial = world.copy_()
    for op in ops:
        apply_op(trial, op)
    return trial


def check_setting(world: World, team: str, cap: str, given: str, owner_yes: bool, before: dict) -> Line:
    members = world.members(team)
    blocked = locked(world, cap) & set(members)
    have = {p for p in members if cap in before[p]}
    missing = set(members) - have - blocked
    info = world.capabilities[cap]
    line = Line(cap, info.name, "on", len(members), on_for=len(have), lockdown=len(blocked))
    if not missing:
        line.already = bool(have)
        line.state = "on" if have else "off"
        return line

    def newly_breaking(ops):
        after = all_rights(_try(world, ops))
        new = {p: breaks(world, after[p]) - breaks(world, before[p]) for p in world.people}
        return after, {p: ids for p, ids in new.items() if ids}

    ops = _ops(world, team, cap, given, set())
    after, bad = newly_breaking(ops)
    inside = set(bad) & set(members)
    approver_of = {r.id: r.approver for r in world.rules}
    left_out: set[str] = set()
    if given == "own_without" and inside and missing - inside:
        left_out = inside
        line.rule_ids = sorted({i for p in left_out for i in bad[p]})
        line.breaking_in_team = len(left_out)
        ops = _ops(world, team, cap, given, left_out)
        after, bad = newly_breaking(ops)
    outsiders = [p for p in world.people if world.people[p].team != team and after[p] - before[p]]
    approvers = {approver_of[i] for ids in bad.values() for i in ids}
    if outsiders:
        approvers.add("security")
    if info.owner and not owner_yes:
        approvers.add("owner")
    line.would_reach = len(outsiders)
    line.would_reach_teams = len({world.people[p].team for p in outsiders})
    line.rule_ids = sorted(set(line.rule_ids) | {i for ids in bad.values() for i in ids})
    line.breaking_in_team = len(left_out) or len(set(bad) & set(members))
    line.breaking_outside = len(set(bad) - set(members))
    if approvers:
        line.state = "waiting"
        line.approvers = [a for a in PRIORITY if a in approvers]
        line.held_for = len(missing)
    else:
        line.ops = ops
        line.on_for = len(have) + len(missing - left_out)
        line.held_for = len(left_out)
        line.approvers = [a for a in PRIORITY if a in {approver_of[i] for i in line.rule_ids}]
    return line


def make_plan(world: World, request: Request, given: str) -> Plan:
    team = request.team
    reading = read_request(request.text)
    before = all_rights(world)
    lines = [check_setting(world, team, cap, given, cap in request.owner_yes, before) for cap in reading.settings]
    questions = [
        f"The request says “{words}”. Which settings do you need? Nothing is switched on from those words."
        for words in reading.unclear
    ]
    ops = []
    for line in lines:
        ops += [op for op in line.ops if op not in ops]
    after = all_rights(_try(world, ops))
    members = world.members(team)
    blocked = {line.setting: locked(world, line.setting) for line in lines}
    waits = {p for p in members for c, out in blocked.items() if c not in after[p] and p not in out}
    locked_out = {p for p in members for c, out in blocked.items() if c not in after[p] and p in out} - waits
    held = [x for x in lines if x.held_for]
    standout = next((x for x in held if x.setting == "event_task"), held[0] if held else None)
    return Plan(
        team, request.id, lines, questions, ops, standout,
        get_all=len(members) - len(waits) - len(locked_out), waiting=len(waits), locked_out=len(locked_out),
        outsiders=sum(1 for p in world.people if world.people[p].team != team and after[p] - before[p]),
    )
