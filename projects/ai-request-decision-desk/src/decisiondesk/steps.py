"""What may happen to an item, and who may do it."""
import csv
import io
from math import isfinite

from pydantic import ValidationError

from .models import Approval, Entry, LogRow, Pilot, Portfolio
from .rules import fingerprint, is_void, plan

TEAM = "AI enablement team"
MAX_ROWS = 2_000


class Refused(Exception):
    """The request was understood and the rules do not allow it."""


class Invalid(Exception):
    """The request cannot be read as it is."""


def step(p: Portfolio, id_: str, action: str, who: str, note: str) -> Portfolio:
    p = p.model_copy(deep=True)
    if action == "reopen":
        entries = [e for e in p.record if e.item.id == id_]
        entry = next((e for e in entries if e.decision != "Approved"), entries[0] if entries else None)
        if not entry:
            raise Refused("This entry is no longer in the record.")
        if entry.decision == "Approved":
            raise Refused("It was approved and runs as a pilot. Judge the pilot instead.")
        if any(i.id == id_ for i in p.items):
            raise Refused("It is already open.")
        p.record.remove(entry)
        p.items.append(entry.item)
        return p

    item = next((i for i in p.items if i.id == id_), None)
    if not item:
        raise Refused("This item is no longer open.")
    r = plan(p).items[id_]
    if action == "close":
        if not r.can_close:
            raise Refused("Only a no or a stop can be closed. This one is still open.")
        p.items.remove(item)
        p.record.append(Entry(decision=r.can_close, title=item.title, department=item.department,
                              reason=r.verdict.reason, item=item))
        return p
    if item.kind == "pilot":
        raise Refused("This is already a running pilot.")
    if action in ("send", "start") and r.call in ("go", "forced") and not 0 < (r.verdict.bar_minutes or 0) <= 10_000:
        raise Refused("With so few a month a pilot could not measure a saving. Correct how many a month first.")
    if action == "send":
        if not r.can_send:
            raise Refused("It is already with the committees." if item.sent and r.call in ("go", "forced")
                          else "Only work that is in this cycle can go to the committees.")
        item.sent, item.approvals = True, {}
        return p
    if action in ("approve", "return"):
        if who == TEAM:
            raise Refused("The AI enablement team cannot decide on its own work. A committee has to.")
        if not item.sent:
            raise Refused("It has not been sent to the committees yet.")
        if r.void:
            raise Refused("The facts changed after a decision. Send it again first.")
        if who not in r.verdict.committees:
            raise Refused(f"The {who} does not decide on this one.")
        if action == "approve" and r.call not in ("go", "forced"):
            raise Refused("It no longer passes the rules. Look at the advice first, or return it.")
        if action == "return" and not note.strip():
            raise Invalid("Say what has to change before you return it.")
        item.approvals[who] = Approval(decision="approved" if action == "approve" else "returned",
                                       facts=fingerprint(item), note=note.strip())
        return p
    if action != "start":
        raise Invalid("Unknown action.")
    if not r.can_start:
        if not item.sent:
            raise Refused("Nothing starts before the committees have decided. Send it first.")
        if is_void(item):
            raise Refused("The facts changed after the approval, so it no longer counts. Send it again.")
        raise Refused(r.status if r.waiting_for else "It no longer passes the rules. Look at the advice again.")
    pilot = Pilot(id=item.id, title=item.title, department=item.department, problem=item.problem, instead=item.instead,
                  volume=item.volume, bar_minutes=r.verdict.bar_minutes, support_hours=item.build_hours,
                  rollout_hours=item.build_hours, goes_outside=item.goes_outside)
    p.items[p.items.index(item)] = pilot
    p.record.append(Entry(decision="Approved", title=item.title, department=item.department,
                          reason=f"By the {' and the '.join(r.verdict.committees)}. {r.verdict.reason}", item=item))
    return p


def read_log(text: str) -> list[LogRow]:
    try:
        lines = list(csv.reader(io.StringIO(text.strip())))
    except csv.Error:
        raise Invalid("The log cannot be read as rows. Look for a quotation mark that is not closed.") from None
    if not lines or not any(lines[0]):
        raise Invalid("The log is empty. Paste rows with a header line.")
    head = [h.strip().lower() for h in lines[0]]
    lacks = [c for c in ("when", "draft", "check", "redo", "slipped", "exposed") if c not in head]
    if lacks:
        raise Invalid(f"The first line has to name the columns. Missing: {', '.join(lacks)}.")
    if len(lines) > MAX_ROWS + 1:
        raise Invalid(f"At most {MAX_ROWS} rows.")
    rows, wrong = [], []
    for n, cells in enumerate(lines[1:], 2):
        if not any(c.strip() for c in cells):
            continue
        d = {h: c.strip().lower() for h, c in zip(head, cells, strict=False)}
        try:
            times = {k: float(d[k] or 0) for k in ("draft", "check", "redo")}
            if not all(isfinite(t) for t in times.values()):
                raise ValueError
            yes = {k: {"yes": True, "no": False, "1": True, "0": False, "": False}[d[k]] for k in ("slipped", "exposed")}
            rows.append(LogRow(when=d["when"].replace(" ", "_"), **times, **yes))
        except (KeyError, ValueError, ValidationError):
            wrong.append(n)
    if wrong:
        raise Invalid(f"Line {', '.join(map(str, wrong[:5]))}: use before or with_ai, minutes as numbers, "
                      "and yes or no for slipped and exposed.")
    if not rows:
        raise Invalid("There is no item under the header line. The log stays as it was.")
    return rows
