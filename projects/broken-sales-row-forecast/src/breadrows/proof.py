"""Decides whether a reading of a day's held lines may be used.

A reading is used only when every sale in it has the price of that day and the right amount,
the day then meets the till's closing total (lines, loaves, money) exactly, and no other
reading that the known kinds of damage allow does the same.
"""

import re
from dataclasses import dataclass

MOST = 60  # largest quantity tried for one line when its own figures give none
LIMIT = 100_000  # partial totals; past this the other readings cannot all be ruled out in time


@dataclass
class Result:
    proven: bool
    reason: str
    records: list | None = None  # per held line: [(bread, qty), ...]


def cents(text):
    m = re.fullmatch(r"\s*(-?)(\d+)(?:[.,](\d{1,2}))?\s*", str(text))
    if not m:
        return None
    return (-1 if m[1] else 1) * (int(m[2]) * 100 + int((m[3] or "0").ljust(2, "0")))


def _whole(text):
    m = re.fullmatch(r"\s*-?(\d{1,2})\s*", text)
    return int(m[1]) if m and int(m[1]) else None


def _of_word(short, name):
    """Is a hand-written short word ("wht") the letters of one word of the name, in order?"""
    for word in name.lower().split():
        if word[0] == short[0]:
            rest = iter(word)
            if all(c in rest for c in short):
                return True
    return False


def _sale(prices, fields):
    """Every sale that one damaged sales line could stand for."""
    _, _, name, qty, price, amount = (fields + [""] * 6)[:6]
    breads = [name] if name in prices else [b for b in prices if name and b.startswith(name)] or list(prices)
    found = set()
    for bread in breads:
        amounts = cents(amount)
        quantities = {q for q in (_whole(qty), _whole(price)) if q}
        if amounts is not None and amounts % prices[bread] == 0 and amounts:
            quantities.add(abs(amounts) // prices[bread])
        if not quantities:
            quantities = set(range(1, MOST + 1))
        # A return can have lost its minus sign.
        found |= {(bread, sign * q) for q in quantities for sign in (1, -1)}
    return [(r,) for r in found]


def _join(left, right):
    return [tuple(sorted(a + b)) for a in left for b in right]


def candidates(day, prices, text, clean_texts=()):
    """Every list of sales that the kinds of damage allow for one held line."""
    found = set()
    if text in clean_texts:
        found.add(())  # sent twice: the copy is no sale
    if ";" not in text:
        notes = [()]
        for n, short in re.findall(r"(\d{1,2})\s+([a-z]+)", text.lower()):
            options = [((b, int(n)),) for b in prices if _of_word(short, b)]
            notes = _join(notes, options)
        found |= {n for n in notes if n}
        return found
    parts = [p.split(";") for p in re.split(r"(?=\d{4}-\d{2}-\d{2};)", text) if p]
    sales = [()]
    for fields in parts:
        sales = _join(sales, _sale(prices, fields))
    found |= set(sales)
    if parts and parts[0][0] != day:
        found.add(())
    return found


def _fitting(options, want):
    """Distinct readings of the whole day that give exactly `want` = (lines, loaves, cents).

    Only two readings per partial total are kept: two are enough to say "more than one"."""
    prices, per_line = options
    states = {(0, 0, 0): {()}}
    for line_options in per_line:
        after = {}
        steps = [(o, len(o), sum(q for _, q in o), sum(q * prices[b] for b, q in o)) for o in line_options]
        for (n, q, c), readings in states.items():
            if len(after) > LIMIT:
                return None
            for option, dn, dq, dc in steps:
                kept = after.setdefault((n + dn, q + dq, c + dc), set())
                for reading in readings:
                    if len(kept) >= 2:
                        break
                    kept.add(tuple(sorted(reading + option)))
        states = after
    return states.get(want, set())


def parse_reading(records, prices):
    """The model's sales for one line as [(bread, qty)], or a sentence saying what is wrong."""
    if not isinstance(records, list):
        return "The AI could not read a held line of this day."
    sales = []
    for r in records:
        try:
            bread, qty, price, amount = r["bread"], r["qty"], cents(r["price"]), cents(r["amount"])
        except (KeyError, TypeError):
            return "The AI's answer is not in the asked form."
        if bread not in prices or type(qty) is not int or not qty:
            return "The AI named no bread or no whole quantity."
        if price != prices[bread]:
            return "The AI's price is not the price of that bread on that day."
        if amount != qty * price:
            return "The AI's amount is not quantity times price."
        sales.append((bread, qty))
    return sales


def _words(reading, other):
    left = list(reading)
    right = list(other)
    for sale in reading:
        if sale in right:
            right.remove(sale)
            left.remove(sale)

    def say(sales):
        return " and ".join(f"{q} {b}" for b, q in sales) or "no further sale"

    return f"{say(left)}, or {say(right)}"


def prove(day, prices, clean, held, total, readings, clean_texts=()):
    """`clean`: [(bread, qty, cents)]; `held`: the held lines' text; `readings`: the model's, per line."""
    if total is None:
        return Result(False, "The closing total of this day cannot be read, so nothing can be proven.")
    want = (total[0] - len(clean), total[1] - sum(r[1] for r in clean),
            total[2] - sum(r[1] * r[2] for r in clean))
    options = [candidates(day, prices, text, clean_texts) for text in held]
    fitting = _fitting((prices, options), want)
    if fitting is None:
        return Result(False, "There are too many possible readings of this day to rule them out.")
    fitting = sorted(fitting)
    if len(fitting) > 1:
        return Result(False, f"Two readings meet the closing total: {_words(fitting[0], fitting[1])}.")
    sales = [parse_reading(r, prices) for r in readings]
    for problem in sales:
        if isinstance(problem, str):
            return Result(False, problem)
    got = (sum(len(s) for s in sales), sum(q for s in sales for _, q in s),
           sum(q * prices[b] for s in sales for b, q in s))
    if got != want:
        return Result(False, "With the AI's reading the day does not meet the closing total.")
    if fitting != [tuple(sorted(x for s in sales for x in s))]:
        return Result(False, "The AI's reading is not one the known kinds of damage can give.")
    return Result(True, "The day now meets the closing total, and no other reading does.", sales)
