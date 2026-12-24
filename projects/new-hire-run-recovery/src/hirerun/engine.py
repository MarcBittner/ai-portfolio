"""Compare what each system holds with what the offer says now, and close the gap one safe call at a time."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from . import systems
from .calendar import add_days, first_payday, monday_on_or_after, payroll_cutoff
from .systems import NAMES, NoAnswer, Refused
from .world import ROLES, Entry, Record, World

NEEDS = {"people": [], "budget": ["people"], "payroll": ["people"], "account": ["people"], "access": ["account"],
         "laptop": ["people"], "loaner": ["people"], "orientation": ["people"]}
STEPS = list(NEEDS)
RUNNABLE = {"look_up", "cancel_extra", "create", "update", "replace", "undo"}


class NotAllowed(ValueError):
    pass


@dataclass
class Action:
    step: str
    kind: str
    why: str
    due: date
    target: dict[str, str] | None = None


@dataclass
class Verdict:
    ready: bool
    reasons: list[str]


def _key(hire: str, step: str) -> str:
    return f"{hire}/{step}"


def held(w: World, hire: str, step: str) -> list[Record]:
    return [r for i in w.known.get(_key(hire, step), []) for r in [w.record(i)] if r.state == "live"]


def money_waits(w: World, hire: str) -> bool:
    h = w.hire(hire)
    return h.facts.salary > h.approved and h.finance_ok != h.facts.salary


def desired(w: World, hire: str) -> dict[str, dict[str, str]]:
    f = w.hire(hire).facts
    if f.withdrawn:
        return {}
    got = {s: (held(w, hire, s) or [None])[0] for s in STEPS}
    start, salary = f.start.isoformat(), str(f.salary)
    pay = got["payroll"]
    if pay and pay.payload["start"] == start and pay.payload["salary"] == salary:
        payday = pay.payload["first payday"]
    else:
        payday = first_payday(f.start, w.today).isoformat()
    login = ".".join(f.name.lower().split())
    out = {"people": {"name": f.name, "role": f.role, "manager": f.manager, "start": start},
           "budget": {"name": f.name, "salary": salary, "start": start},
           "payroll": {"name": f.name, "salary": salary, "start": start, "first payday": payday},
           "account": {"login": login, "active from": start},
           "access": {"apps": ", ".join(ROLES.get(f.role, ["Email", "Chat"])), "active from": start},
           "laptop": {"model": f.laptop},
           "orientation": {"name": f.name, "session": monday_on_or_after(f.start).isoformat()}}
    ordered = got["laptop"].created if got["laptop"] else w.today
    if add_days(ordered, systems.ARRIVES_AFTER) > add_days(f.start, -1):
        out["loaner"] = {"device": "loaner laptop", "from": start}
    return out


def due(w: World, hire: str, step: str) -> date:
    start = w.hire(hire).facts.start
    if step == "laptop":
        return add_days(start, -1 - systems.ARRIVES_AFTER)
    if step == "payroll":
        return payroll_cutoff(first_payday(start, min(start, w.today)))
    return add_days(start, -1)


def show(key: str, value: str) -> str:
    if key == "salary":
        return f"${int(value):,}"
    if key in ("start", "first payday", "active from", "session", "from"):
        d = date.fromisoformat(value)
        return f"{d:%b} {d.day}, {d.year}"
    return value


def _difference(record: Record, target: dict[str, str]) -> str:
    return "; ".join(f"{k} {show(k, record.payload[k])} becomes {show(k, v)}" for k, v in target.items()
                     if record.payload.get(k) != v)


def _decide(w: World, hire: str, step: str, want: dict[str, dict[str, str]]) -> tuple[str, str] | None:
    name, have, target = NAMES[step], held(w, hire, step), want.get(step)
    if _key(hire, step) in w.unknown:
        return "look_up", f"{name} did not answer. Ask what it holds under our reference {hire} before anything is sent again."
    if len(have) > 1:
        return "cancel_extra", f"{name} holds {len(have)} records for one hire. Keep {have[0].id} and cancel the rest."
    record = have[0] if have else None
    if target is None and record is None:
        return None
    if target is None:
        followers = [s for s in STEPS if step in NEEDS[s] and (held(w, hire, s) or _key(hire, s) in w.unknown)]
        if followers:
            return "wait", f"Undone after {', '.join(NAMES[s] for s in followers)}."
        if step == "laptop" and systems.laptop_state(w, record) != "ordered":
            return "person", f"{record.id} is already {systems.laptop_state(w, record)}. Someone must arrange its return."
        if step == "payroll" and w.today > payroll_cutoff(date.fromisoformat(record.payload["first payday"])):
            return "person", "Payroll for the first payday is closed. Someone must stop the payment by hand."
        reason = "The offer was withdrawn." if w.hire(hire).facts.withdrawn else "The ordered laptop now arrives in time."
        return "undo", f"{reason} Cancel {record.id}."
    if step in ("budget", "payroll") and money_waits(w, hire):
        h = w.hire(hire)
        return "wait_finance", (f"The offer says ${h.facts.salary:,}. Finance approved ${h.finance_ok or h.approved:,}. "
                                "No money step runs until finance approves this exact amount.")
    if record is None:
        missing = [s for s in NEEDS[step] if not held(w, hire, s) or _key(hire, s) in w.unknown]
        if missing:
            return "wait", f"Needs {', '.join(NAMES[s] for s in missing)} first."
        return "create", {"laptop": "Order it.", "loaner": "The ordered laptop arrives after the last working day before the "
                          "start. Reserve a loaner."}.get(step, "Not there yet.")
    change = _difference(record, target)
    if not change:
        return "keep", f"{record.id} matches the offer."
    if step == "laptop":
        state = systems.laptop_state(w, record)
        if state != "ordered":
            return "person", f"{change}, but {record.id} is already {state}. Someone must arrange its return first."
        return "replace", f"{change}. {record.id} has not shipped, so cancel it and order again."
    if step == "payroll" and w.today > payroll_cutoff(date.fromisoformat(record.payload["first payday"])):
        return "person", (f"{change}, but payroll closed for {show('first payday', record.payload['first payday'])}. "
                          "Someone must send a correction.")
    return "update", f"{change}."


def plan(w: World, hire: str) -> list[Action]:
    want = desired(w, hire)
    out = []
    for step in STEPS:
        got = _decide(w, hire, step, want)
        if got:
            out.append(Action(step, got[0], got[1], due(w, hire, step), want.get(step)))
    return out


def _log(w: World, hire: str, step: str, call: str, outcome: str, note: str) -> None:
    w.journal.append(Entry(day=w.today, hire=hire, step=step, call=call, outcome=outcome, note=note[:400]))


def _send(w: World, hire: str, step: str, call: str, work) -> bool:
    """Write the intent down, then call. An intent without an outcome is treated as unknown by the next run."""
    key = _key(hire, step)
    w.unknown = [*{*w.unknown, key}]
    _log(w, hire, step, call, "sent", f"{call} at {NAMES[step]}, our reference {hire}")
    try:
        note = work()
    except NoAnswer:
        w.journal[-1].outcome = "no answer"
        w.journal[-1].note += ". No answer came back. It may or may not have happened."
        return False
    except Refused:
        w.journal[-1].outcome = "refused"
        w.journal[-1].note += ". The system refused it. Nothing was changed."
        w.unknown.remove(key)
        return False
    w.unknown.remove(key)
    w.journal[-1].outcome = "done"
    w.journal[-1].note = note if len(note) <= 400 else note[:396] + " ..."
    return True


def _execute(w: World, hire: str, a: Action) -> bool:
    key, have = _key(hire, a.step), held(w, hire, a.step)

    def look_up() -> str:
        found = systems.find(w, a.step, hire)
        w.known[key] = [r.id for r in found]
        return f"Found {', '.join(r.id for r in found)} under our reference" if found else \
            "Nothing found under our reference, so the call never arrived"

    def create() -> str:
        r = systems.create(w, a.step, hire, dict(a.target))
        w.known[key] = [r.id]
        return f"Created {r.id}"

    def update() -> str:
        systems.update(w, have[0], a.target)
        return f"Updated {have[0].id}"

    def cancel() -> str:
        gone = have[1:] if a.kind == "cancel_extra" else have[:1]
        for r in gone:
            systems.cancel(w, r)
        return f"Cancelled {', '.join(r.id for r in gone)}"

    call, work = {"look_up": ("look up", look_up), "create": ("create", create), "update": ("update", update)}.get(
        a.kind, ("cancel", cancel))
    return _send(w, hire, a.step, call, work)


def run(w: World, hire: str) -> None:
    """Take runnable actions until none is left. A step that failed in this run waits for the next one."""
    parked: set[str] = set()
    for _ in range(60):
        todo = next((a for a in plan(w, hire) if a.kind in RUNNABLE and a.step not in parked), None)
        if todo is None:
            return
        if not _execute(w, hire, todo):
            parked.add(todo.step)


def _need(w: World, hire: str, step: str, kind: str, message: str) -> Action:
    a = next((a for a in plan(w, hire) if a.step == step), None)
    if a is None or a.kind != kind:
        raise NotAllowed(message)
    return a


def repeatable(w: World, hire: str, a: Action) -> bool:
    return a.kind == "look_up" and a.target is not None and not (a.step in ("budget", "payroll") and money_waits(w, hire))


def repeat_blindly(w: World, hire: str, step: str) -> None:
    a = _need(w, hire, step, "look_up", "Only a step without an answer can be sent again.")
    if not repeatable(w, hire, a):
        raise NotAllowed("The offer no longer needs this step, or finance has not approved the amount. Nothing was sent.")
    _log(w, hire, step, "create", "sent", "Sent again without looking")
    try:
        r = systems.create(w, step, hire, dict(a.target))
        w.journal[-1].outcome, w.journal[-1].note = "done", f"Sent again without looking: created {r.id}"
    except (NoAnswer, Refused) as e:
        w.journal[-1].outcome = "refused" if isinstance(e, Refused) else "no answer"


def settle(w: World, hire: str, step: str) -> None:
    a = _need(w, hire, step, "person", "This step is not waiting for a person.")
    record = held(w, hire, step)[0]
    if step == "laptop" or a.target is None:
        record.state = "cancelled"
        note = f"A person took back {record.id}" if step == "laptop" else f"A person stopped {record.id}"
    else:
        record.payload.update(a.target)
        note = f"A person corrected {record.id}"
    _log(w, hire, step, "by hand", "person", note)


def approve(w: World, hire: str, amount: int) -> None:
    h = w.hire(hire)
    if not money_waits(w, hire):
        raise NotAllowed("Finance has nothing to approve for this hire.")
    if amount != h.facts.salary:
        raise NotAllowed(f"The offer now says ${h.facts.salary:,}. An approval for ${amount:,} does not cover it.")
    h.finance_ok = amount
    _log(w, hire, "budget", "approve", "person", f"Finance approved ${amount:,}")


def next_day(w: World) -> None:
    w.today = add_days(w.today, 1)


def verdict(w: World, hire: str) -> Verdict:
    f, actions = w.hire(hire).facts, plan(w, hire)
    reasons = []
    for a in actions:
        if a.kind == "keep":
            continue
        late = f" It was due by {a.due:%a, %b} {a.due.day}." if not f.withdrawn and w.today > a.due else ""
        text = {"look_up": "no answer, so nobody knows if the last call arrived", "wait_finance": "waits for finance",
                "person": "needs a person", "wait": "waits for another step", "cancel_extra": "was done twice",
                "undo": "still has to be undone", "create": "not done yet"}.get(a.kind, "still says the old offer")
        reasons.append(f"{NAMES[a.step]}: {text}.{late}")
    return Verdict(not reasons, reasons)
