"""A made-up test set: purchase order PDFs with known answers and defects planted on purpose.

`python -m poerp.testset` measures the reader and the rules on it and writes the result the page shows.
"""

import json
import random
from decimal import Decimal
from pathlib import Path

from .data import CATALOG, INITIAL_STOCK, OLD_PERIOD, XREF, agreement
from .pdfgen import make_pdf
from .reader import read
from .rules import evaluate

LINE_KINDS = {"old_price": "price", "over_stock": "stock", "unknown_item": "item", "part_box": "unit",
              "wrong_line_sum": "arithmetic"}
ORDER_KINDS = ("wrong_total", "missing_po", "unknown_layout")
LABELS = {
    "old_price": "A price from the old agreement", "over_stock": "More than the stock",
    "unknown_item": "An item number nobody knows", "part_box": "Pieces that fill no whole box",
    "wrong_line_sum": "A line that does not multiply", "wrong_total": "A total that does not add up",
    "missing_po": "No PO number", "unknown_layout": "A letter instead of a table",
}
RESULTS = Path(__file__).with_name("testset_results.json")


def _order(rng: random.Random, index: int, layout: str, scanned: bool) -> dict:
    customer = "H2" if layout == "B" else rng.choice(["H1", "H3", "H4", "H5"])
    own = {sku: item for item, sku in XREF.get(customer, {}).items()}
    count = rng.randint(2, 4) if layout == "F" else rng.randint(3, 12)
    lines, planted, amounts = [], {}, {}
    for position, sku in enumerate(rng.sample(list(CATALOG), count)):
        pack = CATALOG[sku][1]
        now = agreement(customer, sku)[-1][2]
        item, qty, unit, price = own.get(sku, sku), rng.randint(1, 9), "BX", now
        if rng.random() < 0.25 and pack == 10:  # a correct line counted in pieces
            qty, unit, price = qty * pack, "EA", (now / pack).quantize(Decimal("0.01"))
        defect = rng.choice(list(LINE_KINDS)) if layout != "F" and rng.random() < 0.2 else None
        if defect == "old_price":
            old = agreement(customer, sku)[0][2]
            price = old if unit == "BX" else (old / pack).quantize(Decimal("0.01"))
        elif defect == "over_stock":
            boxes = INITIAL_STOCK[sku] // pack + rng.randint(1, 20)
            qty = boxes if unit == "BX" else boxes * pack
        elif defect == "unknown_item":
            item = f"ZZ-{rng.randint(100, 999)}"
        elif defect == "part_box":
            qty, unit, price = rng.randint(1, 8) * pack + rng.randint(1, 9), "EA", (now / pack).quantize(
                Decimal("0.01"))
        elif defect == "wrong_line_sum":
            amounts[position] = str(price * qty + rng.randint(1, 40))
        lines.append([item, qty, unit, str(price)])
        if defect:
            planted[position + 1] = defect
    day = f"2026-{rng.randint(5, 12):02d}-{rng.randint(1, 28):02d}"
    assert day > OLD_PERIOD[1]
    order = {"layout": layout, "customer": customer, "po": f"TS-{1000 + index}", "date": day, "lines": lines,
             "amounts": amounts, "rows_per_page": rng.choice([5, 8, 30])}
    if scanned:
        order["scanned"] = True
    whole = {9: "wrong_total", 19: "missing_po"}.get(index % 22)
    if layout == "F":
        whole = "unknown_layout"
    elif whole == "wrong_total":
        order["total"] = str(sum(Decimal(amounts.get(i, Decimal(p) * q)) for i, (_, q, _, p) in enumerate(lines)) + 25)
    elif whole == "missing_po":
        order["po"] = ""
    return {"order": order, "planted": {} if whole else planted, "whole": whole}


def cases() -> list[dict]:
    rng = random.Random(2026)
    plan = [(layout, False) for layout in "ABCE" for _ in range(16)] + [("A", True)] * 8 + [("F", False)] * 4
    return [_order(rng, index, layout, scanned) for index, (layout, scanned) in enumerate(plan)]


def measure(chosen: list[dict]) -> dict:
    kinds = {k: {"kind": k, "label": LABELS[k], "planted": 0, "caught": 0} for k in LABELS}
    out = {"pdfs": len(chosen), "scanned": 0, "lines": 0, "clean_lines": 0, "held_without_need": 0,
           "values": 0, "values_right": 0}
    for case in chosen:
        order = case["order"]
        out["scanned"] += bool(order.get("scanned"))
        doc = read(make_pdf(order))
        result = evaluate(doc, INITIAL_STOCK, {})
        if case["whole"]:
            kinds[case["whole"]]["planted"] += 1
            kinds[case["whole"]]["caught"] += bool(result["held"])
            continue
        lines = {line["n"]: line for line in result["lines"]}
        for n, (item, qty, unit, price) in enumerate(order["lines"], start=1):
            out["lines"] += 1
            read_line = doc["lines"][n - 1] if n <= len(doc["lines"]) else {}
            for key, truth in (("item", item), ("qty", str(qty)), ("unit", unit), ("price", f"{Decimal(price):,.2f}")):
                out["values"] += 1
                out["values_right"] += bool(read_line.get(key)) and read_line[key]["text"] == truth
            holds = {h["rule"] for h in lines[n]["holds"]} if n in lines else set()
            kind = case["planted"].get(n)
            if kind:
                kinds[kind]["planted"] += 1
                kinds[kind]["caught"] += LINE_KINDS[kind] in holds or (n not in lines and bool(result["held"]))
            else:
                out["clean_lines"] += 1
                out["held_without_need"] += bool(holds) or bool(result["held"])
    return {**out, "kinds": list(kinds.values())}


if __name__ == "__main__":
    found = measure(cases())
    RESULTS.write_text(json.dumps(found, indent=1) + "\n")
    print(json.dumps(found, indent=1))
