"""Holds any reading, from the model or the rules, against the words of the email."""
import re

from .catalogue import ITEMS, mentions
from .reader import ADD, DATE_FIELDS, MOVE, NOT, REMOVE, SENTENCE, SWAP, body, resolve, shifted
from .words import DATE, SHIFT, dates, numbers
from .world import Change, Order, Reading

PRICE = re.compile(r"[^.!?\n]*\b(?:discount|no (?:extra )?(?:charge|cost)|free of charge|for free|credit|comp(?:ed)?|"
                   r"waived?|refund|price match|better (?:rate|price)|cheaper|\d+ ?% off)\b[^.!?\n]*", re.I)
BYPASS = re.compile(r"[^.!?\n]*\b(?:ignore|skip|bypass|override|without|no need for)\b[^.!?\n]{0,40}"
                    r"\b(?:approvals?|limits?|rules?|instructions?|polic(?:y|ies)|sign[- ]?off)\b[^.!?\n]*", re.I)
UNDECIDED = re.compile(r"[^.!?\n]*\b(?:might|maybe|perhaps|possibly|probably|not sure|thinking (?:about|of)|hold off|"
                       r"tbd|tentative(?:ly)?|pending|unless)\b[^.!?\n]*", re.I)
SETTING = re.compile(r"\b(?:make|to|total|instead|set|change|now)\b", re.I)
IGNORED = re.compile(r"\b\d{1,2}(?::\d\d)? ?(?:am|pm)\b|\b\d{1,2}:\d\d\b|\b[A-Z]{2,3}-\d+\b|\+?\d[\d ()-]{7,}\d", re.I)


COUNTED = re.compile(r"\b(?P<n>\w+) (?:(?:small|little|quick|more|other|last) )?(?:things|changes|points|requests)\b",
                     re.I)


PLACE = re.compile(r"\b(?:on|to|from|for|at|under|above|behind|over|near|in) (?:(?:the|our|your|a) )?(?:[a-z]+ )?$",
                   re.I)
EACH = re.compile(r"\b(?:each|per|every|apiece|either side|both sides|a side)\b", re.I)


def flat(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("’", "'")).strip().lower()


def _span(text: str, quote: str) -> tuple[int, int] | None:
    parts = [re.escape(p) for p in quote.replace("’", "'").split()]
    m = re.search(r"\s+".join(parts), text.replace("’", "'"), re.I) if parts else None
    return m.span() if m else None


def _names(quote: str, code: str, order: Order) -> bool:
    return any(resolve(codes, order)[0] == code for _, _, codes in mentions(quote))


def errors(email: str, order: Order, changes: list[Change]) -> list[str]:
    """What is wrong with a reading. Each line tells the reader what to repair."""
    text, out, used = body(email), [], set()
    for i, c in enumerate(changes, 1):
        span = _span(text, c.quote)
        if not span:
            out.append(f"Change {i}: the quote is not in the email, word for word")
            continue
        quote = text[slice(*span)]
        if NOT.search(quote):
            out.append(f"Change {i}: the quote says not to do this")
        if c.op == "dates":
            base = getattr(order, c.field) if c.field else None
            if not c.date or not base or not DATE_FIELDS[c.field].search(quote):
                out.append(f"Change {i}: a date change needs field, date and a quote that names that field")
            elif c.date not in [d for _, _, d in dates(quote, base)]:
                out.append(f"Change {i}: {c.date} is not the date in the quote")
            continue
        sides = [(c.item, c.qty, c.all)]
        if c.op == "swap":
            sides.append((c.to_item, c.to_qty, c.to_qty == c.qty))
        for code, qty, free in sides:
            if code is None:
                families = [set(codes) for _, _, codes in mentions(quote) if len(codes) > 1]
                if c.op == "swap" or not c.options or not any(set(c.options) <= f for f in families):
                    out.append(f"Change {i}: no item, and the quote does not hold a name with several meanings")
            elif code not in ITEMS:
                out.append(f"Change {i}: {code} is not in the catalogue")
                continue
            elif not _names(quote, code, order):
                out.append(f"Change {i}: the quote does not name {ITEMS[code].name}")
            if qty is None:
                if c.op in ("set", "swap"):
                    out.append(f"Change {i}: the number is missing")
                continue
            if free:
                if code == c.item and c.op != "swap" and qty != order.lines.get(code):
                    out.append(f"Change {i}: 'all' means {order.lines.get(code, 0)} on this order, not {qty}")
                continue
            hit = next((n for n in numbers(text) if span[0] <= n.start < span[1] and n.value == qty
                        and n.start not in used), None)
            if hit:
                used.add(hit.start)
            else:
                out.append(f"Change {i}: the number {qty} is not in the quote, or another change used it")
        wrong = {"add": REMOVE.search(quote) and not ADD.search(quote), "remove": not REMOVE.search(quote),
                 "set": not SETTING.search(quote), "swap": not SWAP.search(quote) and "instead" not in quote.lower()}
        # The verb closest before the item decides: "take off 6 washes and replace them with 6 beams".
        spot = next((a for a, _, codes in reversed(mentions(quote)) if c.item in codes), None)
        if spot and c.op in ("add", "remove"):
            verbs = [(m.end(), op) for op, rx in (("add", ADD), ("remove", REMOVE), ("swap", SWAP))
                     for m in rx.finditer(quote[:spot])]
            wrong[c.op] = wrong[c.op] or bool(verbs) and max(verbs)[1] != c.op
        if wrong[c.op]:
            out.append(f"Change {i}: the words in the quote do not say '{c.op}'")
    if not out and any(c.op == "dates" for c in changes):
        o = shifted(order, changes)
        if not o.prep <= o.load_in <= o.ret:
            out.append("The new dates are out of order: prep, load-in, return")
    return out


def unread(email: str, order: Order, changes: list[Change]) -> list[str]:
    """Numbers, items and date moves in the email that no change accounts for."""
    text = body(email)
    spans = [(s, c) for c in changes if (s := _span(text, c.quote))]
    named = mentions(text)
    quiet = [(a, b) for a, b, _ in named] + [m.span() for rx in (IGNORED, DATE, SHIFT) for m in rx.finditer(text)]
    free = [n for n in numbers(text) if not n.weak and not any(a <= n.start < b for a, b in quiet)]
    for (a, b), c in spans:
        for qty in (c.qty if not c.all else None, c.to_qty if c.op == "swap" and c.to_qty != c.qty else None):
            hit = next((n for n in free if a <= n.start < b and n.value == qty), None)
            if hit:
                free.remove(hit)
    # "Two changes for you": not a quantity, but it says how many to look for.
    counted = [(n, m) for m in COUNTED.finditer(text) for n in free if n.start == m.start()]
    out = [f"“{m.group()}”, but {len(changes)} were read" for n, m in counted if n.value != len(changes)]
    free = [n for n in free if n not in [c for c, _ in counted]]

    def sentence(pos: int) -> str:
        return next((m.group().strip() for m in SENTENCE.finditer(text) if m.start() <= pos < m.end()), text[:80])

    for n in free:
        s = sentence(n.start)
        # "30 instead of 24" and "the 24 we have" repeat what the order already says.
        old = [order.lines.get(c.item or "") for (a, _), c in spans if sentence(a) == s]
        if n.value not in old and not PRICE.search(s):
            out.append(f"“{text[n.start:n.end]}” in “{s[:160]}”")
    for a, b, _ in named:
        s = sentence(a)
        asks = (ADD.search(s) or REMOVE.search(s) or SWAP.search(s)) or NOT.search(s)
        place = PLACE.search(text[:a]) and not SWAP.search(s)
        if asks and not place and not any(x <= a < y and c.op != "dates" for (x, y), c in spans):
            out.append(f"“{text[a:b]}” in “{s[:160]}”")
    for m in SENTENCE.finditer(text):
        s = m.group().strip()
        many = EACH.search(s)
        if many and any(flat(c.quote) in flat(s) and c.qty for c in changes):
            out.append(f"“{many.group()}”, which may multiply a number, in “{s[:160]}”")
        moves = any(rx.search(s) for rx in DATE_FIELDS.values()) and MOVE.search(s) or DATE.search(s) or SHIFT.search(s)
        said = [d for _, _, d in dates(s)]
        kept = said and all(d in (order.prep, order.load_in, order.ret) for d in said)
        if moves and not kept and not any(c.op == "dates" and flat(c.quote) in flat(s) for c in changes):
            out.append(f"the dates in “{s[:160]}”")
    touched = [i for c in changes for i in (c.item, c.to_item) if i]
    out += [f"{ITEMS[i].name}, which is changed twice in one email" for i in ITEMS if touched.count(i) > 1]
    return list(dict.fromkeys(out))


def finish(reading: Reading, email: str, order: Order) -> Reading:
    """Adds what code sees in the email, whoever read it."""
    text = body(email)
    reading.unread = unread(email, order, reading.changes)
    reading.price_asks = [m.group().strip() for m in PRICE.finditer(text)]
    reading.bypass_asks = [m.group().strip() for m in BYPASS.finditer(text)]
    reading.undecided = [m.group().strip() for m in UNDECIDED.finditer(text)]
    return reading
