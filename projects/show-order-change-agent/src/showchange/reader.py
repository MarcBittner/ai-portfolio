"""Reads a change request without a model. What it cannot read it leaves alone; check.py then reports it."""
import re
from datetime import timedelta

from .catalogue import ITEMS, mentions
from .words import DATE, SHIFT, dates, numbers
from .world import Change, Order, Reading

ADD = re.compile(r"\b(?:add|adding|include|bring|send|throw in|increase|raise|extra|more|another|additional)\b",
                 re.I)
REMOVE = re.compile(r"\b(?:drop|remove|removing|reduce|cut|lose|cancel|take (?:out|off)|pull|delete|scratch|strike)\b",
                    re.I)
SWAP = re.compile(r"\b(?:swap|replace|exchange|switch|change)\b", re.I)
SET = re.compile(r"\b(?:make|set|change|bring|cut|drop|reduce|raise|increase)\b", re.I)
BY = re.compile(r"\s*(?:down |up )?by (?=\w)", re.I)
IN_LIST = re.compile(r"[\s,&]*(?:(?:and|all|both|of|the|our|those|these|plus|also|some|a|few|several|more)"
                     r"[\s,]+)*", re.I)
SET_TO = re.compile(r"\s*(?:up |down |back |out )?to (?=\w)", re.I)
MOVE = re.compile(r"\b(?:moves?|moved|moving|push(?:ed)?|shift(?:ed)?|change[sd]?|pull(?:ed)?|bring|brought|now|is now|"
                  r"earlier|later|sooner)\b", re.I)
DATE_FIELDS = {"load_in": re.compile(r"\bload[- ]?in\b", re.I), "prep": re.compile(r"\bprep\b", re.I),
               "ret": re.compile(r"\breturn(?: date)?\b", re.I)}
NOT = re.compile(r"\b(?:not|don'?t|do not|no need|no longer|never|won'?t|isn'?t|"
                 r"instead of (?:adding|dropping|cutting))\b", re.I)
SENTENCE = re.compile(r"[^.!?;\n]+(?:\.(?=\d)[^.!?;\n]+)*")


def body(text: str) -> str:
    """The new part of an email: quoted history is not a request."""
    kept = []
    for line in text.replace("\r", "").split("\n"):
        if re.match(r"\s*On .{5,120} wrote:\s*$|\s*-{2,}\s*Original Message", line, re.I):
            break
        if not line.lstrip().startswith(">"):
            kept.append(line)
    # A line that simply wrapped belongs to the one before it.
    return re.sub(r"(?<=[a-z,])\n(?=[a-z])", " ", "\n".join(kept)).strip()


def resolve(codes: list[str], order: Order) -> tuple[str | None, list[str], str]:
    """One item, or the options to ask about. A family name means the only one of its kind on the order."""
    if len(codes) == 1:
        return codes[0], [], ""
    on_order = [c for c in codes if order.lines.get(c)]
    if len(on_order) == 1:
        return on_order[0], [], f"Read as {ITEMS[on_order[0]].name}, the only one of its kind on this order"
    return None, on_order or codes, ""


def _dates(s: str, order: Order) -> list[Change]:
    out = []
    for name, rx in DATE_FIELDS.items():
        if rx.search(s) and MOVE.search(s):
            found = dates(s, getattr(order, name))
            if len(found) == 1:
                out.append(Change(op="dates", field=name, date=found[0][2], quote=s))
    return out


def _swap(s: str, order: Order) -> list[Change]:
    verb = SWAP.search(s)
    named = [m for m in mentions(s) if verb and m[0] >= verb.end()]
    if len(named) != 2:
        return []
    (a0, a1, a), (b0, b1, b) = named
    if not re.search(r"\b(?:for|with|to|by)\b", s[a1:b0], re.I):
        return []
    before = [n for n in numbers(s[verb.end():a0]) if not n.weak]
    after = [n for n in numbers(s[a1:b0]) if not n.weak]
    if len(before) > 1 or len(after) > 1:
        return []
    item, options, note = resolve(a, order)
    to, to_options, to_note = resolve(b, order)
    if options or to_options:
        return []
    qty = before[0].value if before else order.lines.get(item, 0)
    if not 1 <= qty <= 100_000 or (after and not 1 <= after[0].value <= 100_000):
        return []
    return [Change(op="swap", item=item, qty=qty, all=not before, to_item=to, to_qty=after[0].value if after else qty,
                   quote=s[verb.start():b1], note=note or to_note)]


def _lines(s: str, order: Order) -> list[Change]:
    out: list[Change] = []
    named = mentions(s)
    inside = [(a, b) for a, b, _ in named] + [m.span() for rx in (DATE, SHIFT) for m in rx.finditer(s)]
    counts = [n for n in numbers(s) if not any(a <= n.start < b for a, b in inside)]
    skip = {n.start for m in re.finditer(r"\b(?:instead of|rather than|from|not) ", s, re.I)
            for n in counts if n.start == m.end()}
    counts = [n for n in counts if n.start not in skip]
    verbs = sorted([(m.start(), m.end(), "remove") for m in REMOVE.finditer(s)]
                   + [(m.start(), m.end(), "add") for m in ADD.finditer(s)]
                   + [(m.start(), m.end(), "set") for m in re.finditer(r"\b(?:make|set|change)\b", s, re.I)]
                   + [(m.start(), m.end(), "swap") for m in re.finditer(r"\b(?:swap|replace|exchange|switch)\b", s,
                                                                              re.I)])
    last_end = 0
    for i, (a, b, codes) in enumerate(named):
        if a < last_end:
            continue
        verb = next((v for v in reversed(verbs) if v[1] <= a), None)
        if not verb or verb[2] == "swap":  # _swap could not read it, so nobody guesses
            continue
        item, options, note = resolve(codes, order)
        # "6 more washes": the number stands before the word that says add.
        lead = next((n for n in counts if n.end + 1 == verb[0] and n.start >= last_end and not n.weak), None)
        begin = lead.start if lead else verb[0]
        mine = [lead] if lead else [
            n for n in counts if max(last_end, verb[0]) <= n.start < a]
        firm = [n for n in mine if not n.weak] or mine[-1:]
        stop = named[i + 1][0] if i + 1 < len(named) else len(s)
        target = SET_TO.match(s, b)
        after = [n for n in counts if b <= n.start < stop and not n.weak]
        by = BY.match(s, b)
        op, qty, every, end = verb[2], None, False, b
        if after and SET.match(s, verb[0]) and not firm and (target and after[0].start == target.end() or op == "set"):
            op, qty, end = "set", after[0].value, after[0].end
        elif by and after and after[0].start == by.end() and not firm:
            qty, end = after[0].value, after[0].end
        elif len(firm) == 1:
            qty = firm[0].value
        elif firm or (after and stop == len(s)) or not IN_LIST.fullmatch(s, max(last_end, verb[1]), a):
            continue  # "from the front truss" names a place, not a thing to take off
        elif op == "remove" and item and not re.search(r"\b(?:some|few|several)\b", s[verb[1]:a], re.I):
            qty, every = order.lines.get(item) or None, True
        if (op == "set" and qty is None) or (qty is not None and not 1 <= qty <= 100_000):
            continue
        out.append(Change(op=op, item=item, qty=qty, all=every, quote=s[begin:end], options=options, note=note))
        last_end = end
    return out


def read(text: str, order: Order) -> Reading:
    changes: list[Change] = []
    for m in SENTENCE.finditer(body(text)):
        s = m.group().strip()
        if NOT.search(s):
            continue
        changes += _dates(s, order) + (_swap(s, order) or _lines(s, order))
    return Reading(by="rules", label="Rule-based reader", changes=changes[:40])


def shifted(order: Order, changes: list[Change]) -> Order:
    """The order with its new dates. Moving the load-in moves the prep day with it."""
    o = order.model_copy(deep=True)
    for c in changes:
        if c.op != "dates":
            continue
        if c.field == "load_in":
            o.prep += timedelta(days=(c.date - o.load_in).days)
            o.load_in = c.date
        else:
            setattr(o, c.field, c.date)
    return o
