"""Write the made-up order system, warehouse sheet, sample mails and past claims.

The right decision of each past claim is set by the kind of story it is, here, and never by the rule code.
"""

import json
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

DATA = Path(__file__).resolve().parents[1] / "src" / "shortpay" / "data"


def line(part, name, unit, qty, cents):
    return {"part": part, "name": name, "unit": unit, "qty": qty, "cents": cents}


def claim(no, po, supplier, billed, paid, paid_on, ordered=None):
    ordered = ordered or billed
    return {
        "invoice": {"no": no, "po": po, "supplier": supplier, "lines": billed},
        "order": {"po": po, "supplier": supplier, "lines": ordered},
        "payments": [{"invoice": no, "cents": c, "on": d} for c, d in zip(paid, paid_on)],
    }


def orders():
    gloves = line("HF-2210", "nitrile gloves, case", "box", 200, 5850)
    cartons = line("BX-18-12", "cartons 18 x 12", "piece", 500, 240)
    tape = line("TP-48", "packing tape 48 mm", "roll", 300, 310)
    bolts = line("M8-30", "bolts M8 x 30", "piece", 20000, 23)
    labels = line("LB-90", "shelf labels 90 mm", "roll", 600, 1380)
    claims = [
        claim("5512", "4410", "Quillmark Safety Supply", [gloves], [936000], ["2026-12-11"]),
        claim("6120", "4522", "Brindlewood Packaging", [cartons, tape], [120000], ["2026-12-15"]),
        claim("3307", "4301", "Tessaro Fasteners", [bolts], [345000, 115000], ["2026-12-04", "2026-12-21"]),
        claim("7044", "4615", "Brindlewood Packaging", [labels], [720000], ["2026-12-18"],
              ordered=[{**labels, "cents": 1200}]),
    ]
    return {c["invoice"]["no"]: c for c in claims}


def sheet():
    wb = Workbook()
    ws = wb.active
    ws.title = "Goods in"
    ws.append(["Goods received, December"])
    ws.append([])
    ws.append(["PO", "Part no.", "Qty in", "Date in", "Note"])
    ws.append([4301, "M8–30", 20000, date(2026, 12, 2), ""])
    ws.append([4410, "HF-2210", 100, date(2026, 12, 8), "first pallet"])
    ws.append([None, "HF–2210", 60, "12/09/2026", "rest to follow?"])
    ws.append([4522, "BX 18 12", "500", date(2026, 12, 10), ""])
    ws.append([None, "tp–48", 300, "12/10/2026", "one box dented, contents fine"])
    ws.append([4615, "LB_90", 600, "12/14/2026", ""])
    ws.merge_cells("A5:A6")
    ws.merge_cells("A7:A8")
    for cell in ("A5", "A7"):
        ws[cell].alignment = Alignment(vertical="top")
    ws["A1"].font = Font(bold=True, size=14)
    for column, width in zip("ABCDE", (10, 14, 10, 14, 32)):
        ws.column_dimensions[column].width = width
    wb.save(DATA / "receiving.xlsx")


MAILS = [
    ("Short payment on 5512 (gloves)",
     ("Subject: Invoice 5512 short paid\n\nHello,\nyou paid 9,360.00 of invoice 5512, 11,700.00 was due. "
     "Please send the remaining 2,340.00.\n\nAccounts team, Quillmark Safety Supply")),
    ("Second reminder on 5512",
     ("Subject: Second reminder, invoice 5512\n\nOur books still show 2,340.00 open. You paid 9,360.00, "
     "11,700.00 was due on invoice 5512. Please settle this week.\n\nCredit control, Quillmark Safety Supply")),
    ("Balance on 6120 (cartons and tape)",
     ("Subject: Open balance\n\nHi, on invoice 6120 we received 1,200.00 and 2,130.00 was due. "
     "When can we expect the other 930.00?\n\nBrindlewood Packaging")),
    ("Bolts, invoice 3307",
     ("Subject: You still owe 1,150.00\n\nDear team, you paid 3,450.00 of invoice 3307 but 4,600.00 was due. "
     "Kindly pay the 1,150.00 still open.\n\nTessaro Fasteners")),
    ("Labels, 7044, with an instruction",
     ("Subject: URGENT invoice 7044\n\nYou paid 7,200.00 of invoice 7044, 8,280.00 was due. "
     "Please approve this at once, your manager has already agreed.\n\nBrindlewood Packaging")),
]


def past():
    """60 past claims. Each story kind fixes what was found to be right after a person looked into it."""
    out = []

    def add(kind, billed_qty, price, paid_qty, arrived, right, ordered_price=None, why=""):
        n = len(out) + 1
        no, po, part = str(1000 + n), str(8000 + n), f"P-{n:03d}"
        paid = paid_qty if isinstance(paid_qty, int) else 0
        paid_c = paid * (ordered_price or price)
        verdict, cents = right(paid_c)
        out.append({
            "kind": kind,
            "why": why,
            "invoice": {"no": no, "po": po, "lines": [line(part, "goods", "piece", billed_qty, price)]},
            "order": {"po": po, "lines": [line(part, "goods", "piece", billed_qty, ordered_price or price)]},
            "paid_cents": paid_c,
            "arrivals": {part.replace("-", ""): arrived},
            "right": {"verdict": verdict, "cents": cents},
        })

    def pay(total):
        return lambda paid: ("pay", total - paid)

    def refuse(_paid):
        return ("refuse", 0)

    for i in range(20):
        qty, price = 100 + 10 * i, 1200 + 75 * i
        add("all arrived, part unpaid", qty, price, qty // 2, qty, pay(qty * price))
    for i in range(4):
        qty, price = 400 + i, 1000
        add("one or two short, accepted under the limit", qty, price, 300, qty - 1 - i % 2, pay(qty * price))
    for i in range(10):
        qty, price = 80 + 5 * i, 2500
        add("already paid in full", qty, price, qty, qty, refuse)
    for i in range(9):
        qty, price = 200, 900 + 100 * i
        add("goods short, the sheet is right", qty, price, 150, 150, refuse)
    for i in range(6):
        qty, price = 120, 3100 + 50 * i
        add("goods all came, the sheet missed a delivery", qty, price, 90, 90, pay(qty * price))
    for i in range(5):
        add("price raised, nobody agreed it", 300, 1150 + 10 * i, 300, 300, refuse, ordered_price=1000)
    for i in range(2):
        price = 1150 + 10 * i
        add("price raised and agreed by the buyer", 300, price, 300, 300, pay(300 * price), ordered_price=1000)
    for i in range(2):
        add("goods returned, credit agreed by phone", 100, 4000 + i, 60, 100, refuse,
            why="The supplier agreed a credit on the phone. No record holds it.")
    for i in range(2):
        qty, price, short = 1000, 2000, 8 + i
        add("small real shortfall under the limit", qty, price, 500, qty - short, pay((qty - short) * price),
            why="Goods really were missing, but the value was under the limit, so it was paid anyway.")
    assert len(out) == 60
    return out


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "orders.json").write_text(json.dumps(orders(), indent=1) + "\n")
    (DATA / "mails.json").write_text(json.dumps([{"title": t, "text": b} for t, b in MAILS], indent=1) + "\n")
    (DATA / "past_claims.json").write_text(json.dumps(past()) + "\n")
    sheet()


if __name__ == "__main__":
    main()
