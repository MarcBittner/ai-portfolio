"""Changes to the assistant's settings, the record of them, and taking one back."""
from dataclasses import dataclass, field
from datetime import UTC, datetime

from .world import Group, Role, World


@dataclass
class Op:
    kind: str  # role, group, assign or set
    role: str = ""
    group: str = ""
    cap: str = ""
    new: bool | None = None
    old: bool | None = None
    name: str = ""
    members: set[str] | None = None


@dataclass
class Entry:
    number: int
    asked_by: str
    approved_by: str
    at: str
    rules: str
    ops: list[Op]
    changes: list[str]
    taken_back: bool = False


@dataclass
class State:
    world: World
    record: list[Entry] = field(default_factory=list)


class Blocked(Exception):
    def __init__(self, by: Entry, number: int):
        super().__init__(
            f"Not taken back: change {by.number} ({by.asked_by}) builds on what change {number} set. "
            f"Take change {by.number} back first."
        )
        self.by = by


def _word(value: bool | None) -> str:
    return "default" if value is None else "on" if value else "off"


def apply_op(world: World, op: Op) -> tuple[Op, str] | None:
    """Do one step. Returns the step with what it replaced, and the same in words, or None if nothing changed."""
    if op.kind == "role":
        if op.role in world.roles:
            return None
        world.roles[op.role] = Role(name=op.name)
        return op, f"Role “{op.name}”: does not exist → created"
    if op.kind == "group":
        if op.group in world.groups:
            return None
        world.groups[op.group] = Group(name=op.name, roles=[], members=set(op.members))
        return op, f"Group “{op.name}” ({len(op.members)} people, kept by hand): does not exist → created"
    if op.kind == "assign":
        group = world.groups[op.group]
        if op.role in group.roles:
            return None
        group.roles.append(op.role)
        return op, f"Group “{group.name}”, role “{world.roles[op.role].name}”: not held → held"
    role = world.roles[op.role]
    old = role.perms.get(op.cap)
    if old == op.new:
        return None
    role.perms[op.cap] = op.new
    done = Op("set", role=op.role, cap=op.cap, new=op.new, old=old)
    return done, f"Role “{role.name}”, {world.capabilities[op.cap].name}: {_word(old)} → {_word(op.new)}"


def _record(state: State, ops: list[Op], asked_by: str, approved_by: str, rules: str) -> Entry:
    done = [r for r in (apply_op(state.world, op) for op in ops) if r]
    entry = Entry(
        number=len(state.record) + 1, asked_by=asked_by, approved_by=approved_by,
        at=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"), rules=rules,
        ops=[op for op, _ in done], changes=[words for _, words in done],
    )
    state.record.append(entry)
    return entry


def switch_on(state: State, plan) -> Entry:
    world = state.world
    yes = [world.capabilities[x.setting].owner for x in plan.lines if x.ops and world.capabilities[x.setting].owner]
    approved = "No approval needed for what was switched on: it breaks no rule."
    if yes:
        approved += f" Yes on file from {', '.join(yes)}."
    held = [x for x in plan.lines if x.held_for]
    rules = f"{len(world.rules)} hospital rules checked on {len(world.people)} people"
    if held:
        rules += "; held and not switched on: " + ", ".join(f"{x.name} for {x.held_for}" for x in held)
    return _record(state, plan.ops, f"the {world.teams[plan.team].name} team", approved, rules)


def change_by_hand(state: State, steps: list[tuple]) -> Entry:
    """A change made by somebody else, used by the tests."""
    ops = [Op(kind, role=role, cap=cap, new=new) for kind, role, cap, new in steps]
    return _record(state, ops, "another administrator", "not recorded", "not checked")


def _rests_on(later: Entry, entry: Entry) -> bool:
    roles = {op.role for op in entry.ops if op.kind == "role"}
    groups = {op.group for op in entry.ops if op.kind == "group"}
    values = {(op.role, op.cap) for op in entry.ops if op.kind == "set"}
    return any(op.role in roles or op.group in groups or (op.role, op.cap) in values for op in later.ops)


def take_back(state: State, number: int) -> Entry:
    entry = next((e for e in state.record if e.number == number), None)
    if entry is None:
        raise ValueError(f"There is no change {number}.")
    if entry.taken_back:
        raise RuntimeError(f"Change {number} is already taken back.")
    for later in state.record[number:]:
        if not later.taken_back and _rests_on(later, entry):
            raise Blocked(later, number)
    world = state.world
    for op in reversed(entry.ops):
        if op.kind == "set":
            perms = world.roles[op.role].perms
            # Only what still stands as this change left it is put back.
            if perms.get(op.cap) == op.new:
                if op.old is None:
                    del perms[op.cap]
                else:
                    perms[op.cap] = op.old
        elif op.kind == "assign":
            if op.role in world.groups[op.group].roles:
                world.groups[op.group].roles.remove(op.role)
        elif op.kind == "group":
            if not world.groups[op.group].roles:
                del world.groups[op.group]
        elif not world.roles[op.role].perms and not any(op.role in g.roles for g in world.groups.values()):
            del world.roles[op.role]
    entry.taken_back = True
    return entry
