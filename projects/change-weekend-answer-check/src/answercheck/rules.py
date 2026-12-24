"""What a change plan may not do. `check` explains every breach; the solver reuses the same limits."""
from dataclasses import dataclass

from .model import Change, Scenario, fmt

RULES = {
    "window": "Work stays inside the change window",
    "backout": "There is still time to back out",
    "shift": "The person doing it is on shift",
    "qualified": "Only people who can do the change do it",
    "approver": "Nobody carries out a change they approved",
    "one_job": "One person, one change at a time",
    "shared_system": "No change runs while its system is down for another",
    "order": "A change waits for the ones it depends on",
    "freeze": "Frozen systems are left alone",
    "backup": "The backup is finished first",
    "deadline": "Security and expiry deadlines are met",
}

BROKEN = {
    "window": "Outside the change window",
    "backout": "No time left to back out",
    "shift": "Owner is off shift",
    "qualified": "Owner cannot do this change",
    "approver": "Approver carries out their own change",
    "one_job": "Owner is on two changes at once",
    "shared_system": "System is in use by another change",
    "order": "Runs before the change it depends on",
    "freeze": "Touches a frozen system",
    "backup": "Starts before the backup is ready",
    "deadline": "Misses its deadline",
    "required": "Required work is not scheduled",
}


@dataclass(frozen=True)
class Slot:
    start: int
    owner: str | None


@dataclass(frozen=True)
class Breach:
    rule: str
    change: str
    text: str


Plan = dict[str, Slot]


def shared(a: Change, b: Change) -> set[str]:
    return (set(a.takes_down) & {*b.takes_down, *b.uses}) | (set(b.takes_down) & {*a.takes_down, *a.uses})


def last_safe_moment(sc: Scenario, c: Change, slot: Slot) -> int:
    """Latest time to decide to back out and still finish the way back in window, shift and before a freeze."""
    limits = [sc.t(w.closes) for w in sc.windows if sc.t(w.opens) <= slot.start < sc.t(w.closes)]
    if slot.owner:
        limits.append(sc.t(sc.person[slot.owner].off))
    limits += [sc.t(f.starts) for f in sc.freezes if f.system in c.takes_down and sc.t(f.starts) > slot.start]
    return min(limits, default=slot.start) - c.backout


def decide_by(sc: Scenario, plan: Plan, cid: str) -> int:
    """Go/no-go time in a plan: the last safe moment, or earlier when later work needs its system, result or owner."""
    c, slot = sc.by_id[cid], plan[cid]
    done = slot.start + c.minutes
    later = [s.start for i, s in plan.items() if i != cid and s.start >= done
             and (cid in sc.by_id[i].after or shared(c, sc.by_id[i]) or s.owner == slot.owner)]
    return min([last_safe_moment(sc, c, slot), *later])


def check(sc: Scenario, plan: Plan) -> list[Breach]:
    out: list[Breach] = []

    def say(rule: str, c: Change, text: str) -> None:
        out.append(Breach(rule, c.id, text))

    def at(t: int) -> str:
        return fmt(sc, t)

    for c in sc.changes:
        slot = plan.get(c.id)
        if slot is None:
            if c.must:
                say("required", c, f"{c.title} has to happen in this window, and the answer does not schedule it.")
            continue
        start, end, back = slot.start, slot.start + c.minutes, slot.start + c.minutes + c.backout
        why_back = f"It ends {at(end)}. If it fails then, {c.backout} minutes of backout run to {at(back)}"

        window = next((w for w in sc.windows if sc.t(w.opens) <= start < sc.t(w.closes)), None)
        if window is None:
            say("window", c, f"It starts {at(start)}, outside every change window.")
        elif end > sc.t(window.closes):
            say("window", c, f"It ends {at(end)}. The window closes {window.closes}.")
        elif back > sc.t(window.closes):
            say("backout", c, f"{why_back}. The window closes {window.closes}, so there is no way back.")

        if slot.owner:
            p = sc.person[slot.owner]
            if start < sc.t(p.on) or end > sc.t(p.off):
                say("shift", c, f"It runs {at(start)} to {at(end)}. The {p.name} is on shift {p.on} to {p.off}.")
            elif back > sc.t(p.off) and not any(b.rule == "backout" and b.change == c.id for b in out):
                say("backout", c, f"{why_back}. The {p.name} goes off shift {p.off}.")
            if slot.owner not in c.can_do:
                say("qualified", c, f"The {slot.owner} cannot do this change. It needs the {' or '.join(c.can_do)}.")
            if slot.owner == c.approved_by:
                say("approver", c, f"The {slot.owner} approved this change, so someone else has to carry it out.")

        for f in sc.freezes:
            if f.system in c.takes_down:
                why = f" ({f.reason})" if f.reason else ""
                if start < sc.t(f.ends) and end > sc.t(f.starts):
                    say("freeze", c, f"It touches {f.system} from {at(start)}. "
                                     f"{f.system} is frozen {f.starts} to {f.ends}{why}.")
                elif start < sc.t(f.starts) < back:
                    say("backout", c, f"{why_back}. {f.system} is frozen from {f.starts}{why}.")

        if c.backup_ready and start < sc.t(c.backup_ready):
            say("backup", c, f"It starts {at(start)}. The backup it would be restored from is ready {c.backup_ready}.")
        if c.due and end > sc.t(c.due):
            say("deadline", c, f"It ends {at(end)}. It is due {c.due}.")

        for a in c.after:
            first = plan.get(a)
            if first is None:
                say("order", c, f"It depends on {a}, which is not in the plan.")
            elif start < first.start + sc.by_id[a].minutes:
                say("order", c, f"It starts {at(start)}, before {a} ends {at(first.start + sc.by_id[a].minutes)}.")

        for other in sc.changes:
            o = plan.get(other.id)
            # report a clash once, on the change that starts second
            if o is None or (o.start, sc.changes.index(other)) >= (start, sc.changes.index(c)):
                continue
            o_end = o.start + other.minutes
            if start >= o_end:
                continue
            if slot.owner and slot.owner == o.owner:
                say("one_job", c, f"The {slot.owner} is still on {other.id} until {at(o_end)}.")
            systems = sorted(shared(c, other))
            if systems:
                say("shared_system", c, f"It starts {at(start)}, while {other.id} has {' and '.join(systems)} "
                                        f"in use until {at(o_end)}.")
    unique: dict[tuple[str, str], Breach] = {}
    for b in out:
        unique.setdefault((b.rule, b.change), b)
    return list(unique.values())
