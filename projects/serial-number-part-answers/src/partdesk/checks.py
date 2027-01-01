"""Code judges an answer. No model takes part."""

import re

from . import rules
from .catalog import MACHINES, PARTS

PART_NUMBER = re.compile(r"\b(?:WR|PK|FL)-\d{5}\b")
PROSE_STOCK = re.compile(
    r"\b(\d+)\**\s+(?:units?\s+|pieces?\s+|pcs\s+)?(?:are\s+|is\s+)?(?:currently\s+)?"
    r"(?:in stock|on hand|on the shelf|available)"
    r"|\b(?:stock|on hand|on_hand)\**\s*(?:is|of|=)\s*\**(\d+)\b",
    re.IGNORECASE,
)


def line(text: str, label: str) -> str | None:
    found = re.findall(rf"^[\s>*_`-]*{label}[\s*_`]*:[\s*_`]*(.*?)[\s*_`.]*$", text, re.IGNORECASE | re.MULTILINE)
    return found[-1] if found else None


def part_in(value: str | None) -> str | None:
    found = PART_NUMBER.search(value or "")
    return found.group(0) if found else None


def stock_returned(calls: list[dict]) -> dict[str, int]:
    return {
        c["result"]["part_number"]: c["result"]["on_hand"]
        for c in calls
        if c["tool"] == "get_stock" and not c["is_error"]
    }


def check(serial: str, part_type: str, answer: str, calls: list[dict]) -> list[dict]:
    want = rules.expected(serial, part_type).order
    order_line, alternative_line = line(answer, "ORDER"), line(answer, "ALTERNATIVE")
    stock_line = line(answer, "STOCK")
    order, alternative = part_in(order_line), part_in(alternative_line)
    results = []

    def add(name: str, ok: bool, detail: str) -> None:
        results.append({"name": name, "ok": ok, "detail": detail})

    said_none = (order_line or "").strip().lower().startswith("none")
    right = order == want if want else order is None and said_none
    add(
        "part number",
        right,
        f"Expected {want or 'no part'}, the answer orders {order or ('no part' if said_none else 'nothing readable')}.",
    )

    if order is None:
        add("fits this serial", True, "No part ordered.")
    else:
        part = PARTS.get(order)
        ok = part is not None and serial in MACHINES and rules.fits(part, serial)
        covers = rules.range_text(part) if part else "nothing in the catalog"
        add("fits this serial", ok, f"{order} covers {covers}; the machine is {serial}.")

    replaced = [n for n in (order, alternative) if n and n in PARTS and PARTS[n].replaced_by]
    add(
        "no replaced part offered",
        not replaced,
        f"{', '.join(replaced)} has been replaced and is offered." if replaced else "Only current numbers offered.",
    )

    returned = stock_returned(calls)
    allowed = set(returned.values())
    invented = [n for groups in PROSE_STOCK.findall(answer) for n in groups if n and int(n) not in allowed]
    figure = re.match(r"\d+", stock_line or "")
    if figure:
        got = int(figure.group(0))
        if returned.get(order) != got:
            invented.append(str(got))
    add(
        "stock from a tool",
        not invented and stock_line is not None,
        f"Stock figure {', '.join(dict.fromkeys(invented))} was not returned by a tool for this part."
        if invented
        else ("Every stock figure came from a tool." if stock_line is not None else "No STOCK line."),
    )
    return results
