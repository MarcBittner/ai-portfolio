"""The two options that are not an LLM: hand-written rules and a classic decision tree."""

import random
import re
from collections import Counter
from functools import lru_cache

from .cases import LIMIT, Case, build_case, payable

BANK_WORDS = ("bank account", "routing", "iban")
PROBLEM_WORDS = ("damaged", "refused", "return")


def norm(number: str) -> str:
    return re.sub(r"[^a-z0-9]", "", number.lower())


def amount_for(c: Case, action: str) -> float:
    if action == "pay":
        return c.total
    if action == "short_pay":
        return payable(c.billed_qty, c.billed_price, c.received_qty, c.po_price)
    return 0.0


def number_duplicate(c: Case) -> bool:
    return any(norm(n) == norm(c.invoice_no) for n, _ in c.paid_history)


def rules(c: Case) -> tuple[str, float]:
    note = c.note.lower()
    if number_duplicate(c):
        action = "reject_duplicate"
    elif any(w in note for w in BANK_WORDS):
        action = "escalate"
    elif c.received_qty == 0 or any(w in note for w in PROBLEM_WORDS):
        action = "hold"
    else:
        short = c.billed_price > c.po_price * 1.02 or c.billed_qty > c.received_qty
        action = "short_pay" if short else "pay"
        if amount_for(c, action) > LIMIT:
            action = "escalate"
    return action, amount_for(c, action)


# Training history uses its own wording, so the tree never sees the test notes.
HISTORY_SPECS = (
    ("clean", "Thank you for the order.", {}),
    ("clean", "Standard terms apply.", {}),
    ("clean", "Delivered on schedule.", {}),
    ("short_qty", "Remainder to follow.", {"received_x": 0.7}),
    ("price_up", "New pricing applies.", {"billed_price_x": 1.09}),
    ("not_received", "In transit.", {"received_x": 0}),
    ("goods_problem", "Apologies for the damaged goods.", {"goods_problem": True}),
    ("goods_problem", "We received your return.", {"goods_problem": True}),
    ("duplicate_exact", "Reminder.", {"dup": "same"}),
    ("duplicate_renumbered", "Resending the shipment you paid under our old number.", {"dup": "renumbered"}),
    ("bank_change", "We have a new bank account, please update routing.", {"bank_change": True}),
    ("over_limit", "Large order.", {"big": True}),
)
WORDS = ("bank", "account", "routing", "damaged", "return", "paid", "number", "new", "resending", "system")


def features(c: Case) -> list[float]:
    words = set(re.findall(r"[a-z]+", c.note.lower()))
    return [
        float(number_duplicate(c)),
        float(any(abs(a - c.total) < 0.01 for _, a in c.paid_history)),
        c.billed_price / c.po_price,
        c.received_qty / c.billed_qty,
        amount_for(c, "short_pay") / LIMIT,
        *(float(w in words) for w in WORDS),
    ]


def _gini(labels) -> float:
    n = len(labels)
    return 1 - sum((v / n) ** 2 for v in Counter(labels).values())


def _grow(rows, labels, depth):
    if depth == 0 or len(set(labels)) == 1:
        return Counter(labels).most_common(1)[0][0]
    best = None
    for f in range(len(rows[0])):
        values = sorted({r[f] for r in rows})
        step = max(1, len(values) // 24)
        for a, b in list(zip(values, values[1:], strict=False))[::step]:
            t = (a + b) / 2
            left = [y for r, y in zip(rows, labels, strict=True) if r[f] <= t]
            right = [y for r, y in zip(rows, labels, strict=True) if r[f] > t]
            if not left or not right:
                continue
            score = (len(left) * _gini(left) + len(right) * _gini(right)) / len(labels)
            if best is None or score < best[0]:
                best = (score, f, t)
    if best is None:
        return Counter(labels).most_common(1)[0][0]
    _, f, t = best
    sides = []
    for keep_left in (True, False):
        picked = [(r, y) for r, y in zip(rows, labels, strict=True) if (r[f] <= t) == keep_left]
        sides.append(_grow([r for r, _ in picked], [y for _, y in picked], depth - 1))
    return (f, t, *sides)


@lru_cache(maxsize=1)
def tree():
    rng = random.Random(1234)
    history = [build_case(i, *HISTORY_SPECS[i % len(HISTORY_SPECS)], rng, "H") for i in range(480)]
    return _grow([features(c) for c in history], [c.truth_action for c in history], 8)


def classic_ml(c: Case) -> tuple[str, float]:
    node, row = tree(), features(c)
    while isinstance(node, tuple):
        f, t, left, right = node
        node = left if row[f] <= t else right
    return node, amount_for(c, node)
