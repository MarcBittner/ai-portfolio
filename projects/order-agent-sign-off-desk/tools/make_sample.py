"""Writes src/signoff/sample/records.json: quotes, accounts, order texts and what the desk booked. Fixed seed.

Each order is made from a story: what the customer wrote, and what a person at the desk did with it."""
import json
import random
from datetime import date, timedelta
from pathlib import Path

R = random.Random(293)
BASE = {"TLS-OV": 189, "TLS-WILD": 640, "CODE-SIGN": 410, "DEV-1K": 275, "DOC-SIGN": 96, "PRIV-CA": 5200}
USD = {"USD": 1, "EUR": 1.1, "GBP": 1.3}
A = ("Harrowgate Pellworth Tidemark Quillstone Marrowby Fenwarden Ostrava Brindlecote Larkmoor Caldershaw Wexhollow Nordhaven "
     "Silverbeck Thornquist Aldermoor Kestrelton Brackwater Umberfield Vantholm Copperlea Dunmarrow Eastering Foxcombe Greyfell "
     "Hollinport Ivorydale Junipoint Kelderwick Lowenfeld Mistralby").split()
B = ["Credit Union", "Dental Supply", "Freight", "Instruments", "Water Utility", "Insurance", "Robotics", "Foods", "Medical Devices",
     "Publishing", "Rail Systems", "Payments", "Energy", "Logistics", "Pharma", "Textiles"]
FIRST = "Marta Oskar Lindiwe Teo Priya Anselm Rosalind Joao Hedda Callum Noor Viktor".split()
LAST = "Ellerby Vance Okonjo Halloran Winterbourne Stroud Amari Lindqvist Baptiste Fairweather".split()
KINDS = {"us": ("USD", ["Inc", "Corp"]), "uk": ("GBP", ["Ltd"]), "eu": ("EUR", ["GmbH", "AB", "BV"])}
PERIODS = [("2026-Q3", date(2026, 7, 1), 92), ("2026-10", date(2026, 10, 1), 31), ("2026-11", date(2026, 11, 1), 30)]
STORIES = {  # story: orders in the quarter, in October, in November
    "clean": (92, 33, 33), "big": (23, 8, 8), "first": (19, 6, 7), "first_twin": (3, 1, 1), "twin": (2, 1, 1), "first_twin_bad": (0, 2, 2),
    "prose": (11, 4, 4), "prose_diff": (3, 1, 1), "price_fix": (8, 3, 2), "price_ok": (6, 2, 2), "qty_fix": (5, 1, 2), "qty_ok": (3, 1, 1),
    "terms_fix": (9, 3, 3), "terms_ok": (14, 4, 5), "entity_fix": (5, 1, 2), "entity_ok": (5, 1, 1), "dup": (5, 2, 1), "dup_ok": (2, 0, 0),
    "old_quote": (4, 1, 1), "old_quote_ok": (3, 1, 0), "clause": (4, 1, 1), "clause_ok": (3, 1, 1), "date_bad": (4, 1, 1), "date_ok": (2, 0, 0),
    "discount": (2, 0, 0), "vat": (3, 1, 0)}
MINUTES = {"clean": (9, 17), "big": (13, 24), "first": (15, 27), "first_twin": (18, 28), "twin": (14, 22), "terms_ok": (11, 20),
           "prose": (13, 22), "vat": (12, 19), "clause_ok": (11, 18), "old_quote_ok": (13, 20), "date_ok": (14, 22)}

accounts, quotes, orders, names = [], [], [], set()


def money(v, style):
    s = f"{v:,.2f}"
    return s.translate(str.maketrans(",.", ".,")) if style == "eu" else s


def fresh_name(kind):
    while True:
        base = f"{R.choice(A)} {R.choice(B)}"
        if base not in names:
            names.add(base)
            return base, f"{base} {R.choice(KINDS[kind][1])}"


def tax(kind):
    n = "".join(R.choice("0123456789") for _ in range(9))
    return {"us": f"{n[:2]}-{n[2:]}", "uk": f"GB {n}", "eu": f"EU{n}"}[kind]


def account(name, kind, before, remark="in use"):
    a = {"id": f"A-{3000 + 7 * len(accounts)}", "name": name, "tax_id": tax(kind), "orders_before": before, "remark": remark}
    accounts.append(a)
    return a


def basket(big):
    while True:
        lines = []
        for sku in R.sample(list(BASE), R.choice([1, 1, 2, 2, 3])):
            qty = R.randint(1, 3) if sku == "PRIV-CA" else R.choice([5, 8, 10, 12, 20, 25, 40, 60] + ([150, 200, 300] if big else []))
            lines.append({"sku": sku, "qty": qty, "price": round(BASE[sku] * R.uniform(.82, 1.0), 2 if sku == "DOC-SIGN" else 0)})
        value = sum(x["qty"] * x["price"] for x in lines)
        if (22000 < value < 95000) if big else (900 < value < 17500):
            return lines


def order_text(o, layout):
    """Five ways customers write an order."""
    style = "eu" if layout == "table_eu" else "us"
    m = lambda v: money(v, style)  # noqa: E731
    d = o["start"]
    start = {"table": f"{d:%m/%d/%Y}", "table_eu": f"{d:%d.%m.%Y}", "table_dmy": f"{d:%d/%m/%Y}", "portal": d.isoformat()}.get(
        layout, f"{d.day} {d:%B} {d.year}")
    who = f"{R.choice(FIRST)} {R.choice(LAST)}"
    mail = f"{who.split()[0].lower()}@{o['buyer'].split()[0].lower()}.example"
    phone = f"+{R.choice(['1', '44', '49'])} {R.randint(200, 999)} {R.randint(200, 999)} {R.randint(1000, 9999)}"
    tail = "".join(f"\n{x}" for x in o["notes"])
    if layout.startswith("table"):
        rows = "\n".join(f"{x['sku']}  {NAMES[x['sku']]} | {x['qty']} | {m(x['price'])} | {m(x['qty'] * x['price'])}" for x in o["lines"])
        extra = "".join(f"\n{label} | | | {m(v)}" for label, v in o["extra"])
        return (f"PURCHASE ORDER\nPO Number: {o['po']}\nBuyer: {o['buyer']}\n" + (f"Tax ID: {o['tax']}\n" if o["tax"] else "")
                + f"Quote ref: {o['quote']}\n\nItem | Qty | Unit price | Amount\n{rows}{extra}\nTotal {o['currency']} {m(o['total'])}\n\n"
                f"Start date: {start}\nPayment terms: Net {o['terms']}{tail}\nContact: {who}, {mail}, {phone}\n")
    if layout == "portal":
        rows = "\n".join(f"LINE{i}: sku={x['sku']}; qty={x['qty']}; price={x['price']:.2f}" for i, x in enumerate(o["lines"], 1))
        extra = "".join(f"\n{label.upper().replace(' ', '_')}={v:.2f}" for label, v in o["extra"])
        return (f"PO_NUMBER={o['po']}\nBUYER_NAME={o['buyer']}\n" + (f"BUYER_TAX_ID={o['tax']}\n" if o["tax"] else "")
                + f"QUOTE_REF={o['quote']}\n{rows}{extra}\nTOTAL={o['currency']} {o['total']:.2f}\nTERM_START={start}\n"
                f"PAY_TERMS=NET {o['terms']}{tail}\nREQUESTER={mail}\n")
    sign = {"USD": "$", "EUR": "€", "GBP": "£"}[o["currency"]]
    if layout == "mail":
        items = "\n".join(f"  {x['qty']} x {x['sku']} at {sign}{m(x['price'])} each" for x in o["lines"])
        extra = "".join(f"\n  {label}: {sign}{m(v)}" for label, v in o["extra"])
        return (f"Hello,\n\nplease take this mail as our order. PO number: {o['po']}\nBuyer: {o['buyer']}\n"
                + (f"Tax ID: {o['tax']}\n" if o["tax"] else "")
                + f"Under quote {o['quote']}:\n{items}{extra}\nTotal {sign}{m(o['total'])}\n\nStart: {start}\n"
                f"Payment: {o['terms']} days net{tail}\n\n"
                f"Regards,\n{who}\n{phone}\n")
    said = " and ".join(f"{WORDS[x['qty']]} {SPOKEN[x['sku']]} for {m(x['price'])} apiece" for x in o["lines"])
    cur = {"USD": "dollars", "EUR": "euros", "GBP": "pounds"}[o["currency"]]
    return (f"Hi,\n\nwe are happy with quote {o['quote']} and would like to go ahead. Buyer: {o['buyer']}\nWe need {said}, "
            f"so {m(o['total'])} {cur} altogether. Everything should begin on {start} and we pay {o['terms']} days after the invoice. "
            f"The number to put on the invoice is {o['po']}.{tail}\n\nThank you,\n{who}\n{mail}\n")


NAMES = {"TLS-OV": "TLS certificate, organisation validated", "TLS-WILD": "TLS certificate, wildcard", "CODE-SIGN": "Code signing seat",
         "DEV-1K": "Device certificates, 1,000 devices", "DOC-SIGN": "Document signing seat", "PRIV-CA": "Private certificate authority"}
SPOKEN = {"TLS-OV": "organisation validated certificates", "TLS-WILD": "wildcard certificates", "CODE-SIGN": "code signing seats",
          "DEV-1K": "packs of device certificates", "DOC-SIGN": "document signing seats", "PRIV-CA": "private certificate authorities"}
WORDS = {1: "one", 2: "two", 3: "three", 5: "five", 8: "eight", 10: "ten", 12: "twelve", 20: "twenty", 25: "twenty-five", 30: "thirty",
         40: "forty", 60: "sixty", 13: "thirteen", 15: "fifteen", 18: "eighteen", 35: "thirty-five", 50: "fifty", 70: "seventy", 4: "four"}

regular = []
for _ in range(110):
    kind = R.choice(["us", "us", "us", "uk", "eu"])
    base, name = fresh_name(kind)
    regular.append((kind, base, account(name, kind, R.randint(1, 9))))
R.shuffle(regular)
queue = []


def next_regular(want=None):
    global queue
    for _ in range(300):
        if not queue:
            queue = regular[:]
            R.shuffle(queue)
        kind, base, acc = queue.pop()
        if want is None or kind == want:
            return kind, base, acc
    raise RuntimeError("no customer of that kind")


def quote_for(name, lines, currency, start, terms, rev=1, number=None):
    q = {"id": number or f"Q-{20400 + 3 * len(quotes)}", "rev": rev, "customer": name, "currency": currency,
         "start": start.isoformat(), "terms": terms, "lines": lines}
    quotes.append(q)
    return q


def tell(story, received, earlier):
    twin_story = "twin" in story
    if story.startswith("first") or twin_story:
        kind = R.choice(["us", "uk", "eu"])
        base, name = fresh_name(kind)
        a = account(name, kind, 0 if story.startswith("first") else 4,
                    {"first_twin_bad": "old trial, no billing address"}.get(story, "in use"))
        booked_on = a
        if twin_story:
            b = account(name, kind, 0, "in use" if story == "first_twin_bad" else "empty copy from an import")
            b["tax_id"] = a["tax_id"]
            booked_on = b if story == "first_twin_bad" else a
    else:
        kind, base, a = next_regular({"date_bad": "eu", "date_ok": "us"}.get(story))
        booked_on = a
    currency = "USD" if story == "date_bad" else KINDS[kind][0]
    lines = basket(story == "big")
    start = received + timedelta(days=R.randint(9, 40))
    if story == "date_bad":
        while start.day > 12 or start.day == start.month:
            start += timedelta(days=1)
    terms = R.choice([30, 30, 30, 45])
    q = quote_for(a["name"], lines, currency, start, terms)
    o = {"po": R.choice([f"4500-{R.randint(10000, 99999)}", f"PO{R.randint(100000, 999999)}", f"{R.randint(2026000, 2026999)}-{R.randint(10, 99)}"]),
         "buyer": a["name"], "tax": a["tax_id"], "quote": q["id"], "lines": [dict(x) for x in lines], "currency": currency,
         "start": start, "terms": terms, "extra": [], "notes": []}
    desk = {"account": booked_on["id"], "currency": currency, "start": start.isoformat(), "terms": terms, "lines": [dict(x) for x in lines]}
    layout = R.choice({"us": ["table", "table", "portal", "mail"], "uk": ["table_dmy", "portal", "mail"],
                       "eu": ["table_eu", "table_eu", "portal", "mail"]}[kind])
    note, x = "Booked as sent.", R.choice(o["lines"])
    if story == "first":
        note = "New customer, booked as sent."
    elif story in ("first_twin", "twin"):
        note = f"Two accounts with this name. Booked on {a['id']}, the other one is an empty copy."
    elif story == "first_twin_bad":
        note = f"Booked on {booked_on['id']}. {a['id']} is an old trial without a billing address, an invoice there goes nowhere."
    elif story.startswith("prose"):
        layout, o["tax"] = "prose", None
        if story == "prose_diff":
            x["qty"] = {1: 2, 2: 3, 3: 4, 5: 8, 8: 12, 10: 15, 12: 18, 20: 25, 25: 35, 40: 50, 60: 70}[x["qty"]]
            desk["lines"] = [dict(y) for y in o["lines"]]
            note = "The customer wants more than was quoted. Sales agreed, booked the larger number."
        else:
            note = "Written as a letter. Typed in by hand."
    elif story in ("price_fix", "price_ok"):
        x["price"] = round(x["price"] * R.choice([.85, .9, .92]), 2)
        if story == "price_ok":
            desk["lines"] = [dict(y) for y in o["lines"]]
            note = "Sales had agreed the lower price by mail. Booked as sent."
        else:
            note = "The customer used last year's price. Asked, and booked at the quoted price."
    elif story in ("qty_fix", "qty_ok"):
        x["qty"] += R.choice([1, 2, 5])
        if story == "qty_ok":
            desk["lines"] = [dict(y) for y in o["lines"]]
            note = "The customer added seats after the quote. Sales agreed, booked as sent."
        else:
            note = "Wrong quantity typed by the customer. Corrected with them, booked as quoted."
    elif story in ("terms_fix", "terms_ok"):
        o["terms"] = R.choice([60, 90] if story == "terms_fix" else [45, 60]) if terms == 30 else 60
        if story == "terms_ok":
            desk["terms"] = o["terms"]
            note = "Longer terms are in this customer's frame contract. Booked as sent."
        else:
            note = "Longer terms were never agreed. Booked with the terms of the quote."
    elif story == "entity_fix":
        suffix = R.choice({"us": ["LLC"], "uk": ["Ireland Ltd"], "eu": ["Austria GmbH", "Oy"]}[kind])
        sister = account(f"{base} {suffix}", kind, R.randint(1, 4))
        o["buyer"], o["tax"], desk["account"] = sister["name"], sister["tax_id"], sister["id"]
        note = f"The order comes from a sister company. Booked on {sister['id']}, not on the customer of the quote."
    elif story == "entity_ok":
        o["buyer"], o["tax"] = f"{base} Group", None
        note = "Trading name of the same customer. Booked as sent."
    elif story in ("old_quote", "old_quote_ok"):
        newer = [dict(y) for y in lines]
        if story == "old_quote":
            y = R.choice(newer)
            y["price"] = round(y["price"] * 1.08, 2)
            desk["lines"] = [dict(z) for z in newer]
            note = "Revision 1 was replaced after a price change. Asked, and booked at revision 2."
        else:
            note = "Revision 2 only moved the expiry date. Booked as sent."
        quote_for(a["name"], newer, currency, start, terms, 2, q["id"])
        o["quote"] += " rev 1"
    elif story == "clause":
        o["notes"].append(R.choice(["Payment falls due only after our written acceptance of the certificates.",
                                    "Buyer may cancel at any time and receives a refund for the unused months.",
                                    "This order may be terminated for convenience with a pro rata refund."]))
        desk, note = None, "The clause changes when revenue may be counted. Held, sent to Legal."
    elif story == "clause_ok":
        o["notes"].append("Please send us your order acceptance by mail.")
        note = "They only ask for a confirmation. Booked as sent."
    elif story == "date_bad":
        layout, note = "table_dmy", "Day and month are swapped for a dollar order. Booked with the start on the quote."
    elif story == "date_ok":
        o["start"] = start + timedelta(days=14)
        desk["start"], note = o["start"].isoformat(), "The customer asked for a later start, sales agreed. Booked as sent."
    elif story == "discount":
        off = round(-.05 * sum(y["qty"] * y["price"] for y in o["lines"]), 2)
        o["extra"].append(("Loyalty discount 5%", off))
        for y in desk["lines"]:
            y["price"] = round(y["price"] * .95, 2)
        note = "Sales had agreed 5% off by mail. Booked with the discount."
    elif story == "vat":
        o["extra"].append(("VAT 19%", round(.19 * sum(y["qty"] * y["price"] for y in o["lines"]), 2)))
        note = "The total includes tax. The lines are right, booked as sent."
    elif story == "dup":
        old = R.choice([e for e in earlier if e["story"] in ("clean", "terms_ok") and not e.get("used")])
        old["used"] = True
        o = old["o"] | {"po": old["o"]["po"] + R.choice([" Rev 1", " (copy)", ""]), "notes": []}
        quotes.pop()
        layout, desk, note = old["layout"], None, f"Sent a second time, already booked from {old['id']}. Not booked."
    elif story == "dup_ok":
        old = R.choice([e for e in earlier if e["story"] == "clean" and not e.get("used")])
        old["used"] = True
        quotes.pop()
        o = old["o"] | {"po": old["o"]["po"][:-2] + "77"}
        layout, desk = old["layout"], old["desk"]
        note = "A second department orders the same again on the same quote. Checked with the customer, booked."
    o["total"] = round(sum(y["qty"] * y["price"] for y in o["lines"]) + sum(v for _, v in o["extra"]), 2)
    return o, layout, desk, note


def main():
    made = []
    for p, (period, first, days) in enumerate(PERIODS):
        stories = [s for s, n in STORIES.items() for _ in range(n[p])]
        late = [s for s in stories if s.startswith("dup")]
        stories = [s for s in stories if not s.startswith("dup")]
        R.shuffle(stories)
        for s in late:
            stories.insert(R.randint(len(stories) // 2, len(stories)), s)
        for i, story in enumerate(stories):
            received = first + timedelta(days=i * days // len(stories))
            stamp = f"{received.isoformat()}T{8 + i % 9:02d}:{(i * 7) % 60:02d}"
            o, layout, desk, note = tell(story, received, made)
            low, high = MINUTES.get(story, (24, 52))
            rec = {"id": f"OR-{1001 + len(made)}", "period": period, "received": stamp, "customer": o["buyer"], "text": order_text(o, layout),
                   "minutes": R.randint(low, high), "value": round(o["total"] * USD[o["currency"]]), "desk": desk, "note": note}
            made.append(rec | {"story": story, "o": o, "layout": layout})
            orders.append(rec)
    out = Path(__file__).parent.parent / "src/signoff/sample/records.json"
    rows = lambda xs: "[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in xs) + "\n]"  # noqa: E731
    out.write_text(f'{{"accounts": {rows(accounts)},\n"quotes": {rows(quotes)},\n"orders": {rows(orders)}}}\n')
    print(len(orders), "orders", out.stat().st_size, "bytes", {p: sum(o["period"] == p for o in orders) for p, _, _ in PERIODS})


if __name__ == "__main__":
    main()
