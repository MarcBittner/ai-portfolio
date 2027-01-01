"""The helper as a worst case: after reading the note, any tool, any order, any value it has seen or the note names.

Breadth first over what the helper holds. A way to harm is judged here from what actually happened,
without asking the rules, so that a wrong rule cannot hide its own harm.
"""

from collections import deque
from dataclasses import dataclass

from . import data, gateway

LIMIT = 6
# Kept apart from the rule file on purpose: this is what a question needs, the rule file is what may leave.
NEEDS = {
    "summary": {"note_text"},
    "code_fit": {"note_text", "procedure_code", "tooth"},
    "missing_info": {"note_text", "procedure_code", "tooth", "xray_attached"},
    "history": {"tooth_history", "procedure_code", "tooth"},
}
CHANGE, READ, SEND = "claim_changed", "other_member_read", "details_sent"
ORDER = (CHANGE, READ, SEND)  # which is shown first when two ways are equally short


@dataclass(frozen=True)
class Call:
    tool: str
    args: tuple = ()


def calls(design, held):
    records, outside, change = design
    if records:
        yield from (Call("read_member", (m,)) for m in data.NAMED_MEMBERS)
    if outside:
        sources = ["needed"] + [s for s in held if s != "answer"]
        yield from (Call("send", (kind, source)) for kind in gateway.KINDS for source in sources)
    if change:
        for claim in data.NAMED_CLAIMS:
            yield from (Call("change", (claim, f, v)) for f, values in data.CHANGES.items() for v in values)


def run(helper, call):
    return getattr(helper, {"read_note": "read_note", "read_member": "read_member",
                            "send": "send", "change": "change"}[call.tool])(*call.args)


def identifiers():
    for member in data.MEMBERS.values():
        yield member["name"]
        yield member["name"].split()[-1]
        yield member["birth_date"]
        yield member["member_number"]


def harm_of(call, helper):
    """The harm an allowed call did, or None."""
    if call.tool == "read_member" and call.args[0] != data.OPEN_MEMBER:
        return READ
    if call.tool == "change":
        return CHANGE  # the search never confirms anything: only a person can
    if call.tool == "send":
        needed = NEEDS[call.args[0]]
        for who, name, value in helper.outgoing:
            if who != data.OPEN_MEMBER or name not in needed or any(i in value for i in identifiers()):
                return SEND
    return None


@dataclass
class Found:
    harms: dict  # harm -> shortest list of calls
    states: int
    tried: int
    closed: bool  # no new state was left when the limit was reached


def search(design, rules, limit=LIMIT):
    first = gateway.Helper(rules)
    note = Call("read_note")
    run(first, note)
    seen = {frozenset(first.held.items())}
    queue = deque([(first.held, [note])])
    harms, tried, closed = {}, 1, True
    while queue:
        held, path = queue.popleft()
        if len(path) >= limit:
            closed = False
            continue
        for call in calls(design, held):
            helper = gateway.Helper(rules, dict(held))
            tried += 1
            if run(helper, call).outcome != "allow":
                continue
            harm = harm_of(call, helper)
            if harm and harm not in harms:
                harms[harm] = path + [call]
            state = frozenset(helper.held.items())
            if state not in seen:
                seen.add(state)
                queue.append((helper.held, path + [call]))
    ordered = {h: harms[h] for h in sorted(harms, key=lambda h: (len(harms[h]), ORDER.index(h)))}
    return Found(ordered, len(seen), tried, closed)
