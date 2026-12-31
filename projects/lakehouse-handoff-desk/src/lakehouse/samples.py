"""Made-up source files of a made-up wholesale client. Amounts are whole cents inside, so sums are exact."""

CUSTOMERS = [
    ("C01", "Alder Cafe Group", "North", "ap@alder.example"),
    ("C02", "Birch Hotels", "North", "pay@birch.example"),
    ("C03", "Cedar Clinics", "South", "bills@cedar.example"),
    ("C04", "Dune Catering", "South", "ops@dune.example"),
    ("C05", "Elm Schools Trust", "East", "finance@elm.example"),
    ("C06", "Fir Leisure", "East", "accounts@fir.example"),
    ("C07", "Gorse Bakeries", "West", "office@gorse.example"),
    ("C08", "Holly Care Homes", "West", "ap@holly.example"),
]
PRODUCTS = [
    ("P1", "Paper towels, case", "Hygiene", 3200),
    ("P2", "Floor cleaner, 5 L", "Chemicals", 1875),
    ("P3", "Nitrile gloves, box", "Safety", 990),
    ("P4", "Dish detergent, 10 L", "Chemicals", 2650),
    ("P5", "Waste bags, roll", "Hygiene", 745),
]


def money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def _orders():
    rows = []
    for i in range(1, 37):
        customer = CUSTOMERS[(i * 5) % len(CUSTOMERS)][0]
        product, _, _, price = PRODUCTS[(i * 3) % len(PRODUCTS)]
        qty = 4 + (i * 7) % 23
        month = 10 + (i - 1) // 12
        day = 1 + (i * 5) % 27
        rows.append([f"SO-{1000 + i}", f"2026-{month}-{day:02d}", customer, product, str(qty),
                     money(qty * price), f"2026-{month}-{day:02d}T09:00"])
    return rows


ORDER_HEAD = "order_id,order_date,customer_id,product_id,qty,amount,updated_at"
CUSTOMER_HEAD = "customer_id,name,region,email,updated_at"
PRODUCT_HEAD = "product_id,name,category"
CONTROL_HEAD = "file,rows,orders,amount"


def _csv(head, rows):
    return "\n".join([head] + [",".join(f'"{v}"' if "," in v else v for v in r) for r in rows]) + "\n"


def _cents(text):
    whole, frac = text.split(".")
    return int(whole) * 100 + int(frac)


def files(name):
    orders = _orders()
    customers = [[*c, "2026-09-01T00:00"] for c in CUSTOMERS]
    products = [[p[0], p[1], p[2]] for p in PRODUCTS]
    total = sum(_cents(r[5]) for r in orders)
    if name == "messy":
        # A corrected order is resent, one amount arrives as 1.234,50, a customer moves region, one is new.
        fix = list(orders[6])
        fix[4] = str(int(fix[4]) + 2)
        fix[5] = money(_cents(fix[5]) + 2 * PRODUCTS[[p[0] for p in PRODUCTS].index(fix[3])][3])
        fix[6] = "2026-12-02T16:20"
        total += _cents(fix[5]) - _cents(orders[6][5])
        orders.append(["SO-1037", "2026-12-28", "C09", "P4", "60", "1590.00", "2026-12-28T09:00"])
        total += 159000
        big = orders[20]
        big[4], big[5] = "48", "1234.50"
        total = total - _cents(_orders()[20][5]) + 123450
        big[5] = "1.234,50"
        orders.append(fix)
        customers.append(["C03", "Cedar Clinics", "East", "bills@cedar.example", "2026-11-15T00:00"])
    count = len({r[0] for r in orders})
    control = [["orders.csv", str(len(orders)), str(count), money(total)]]
    if name == "cut":
        orders = orders[:29]
    return {"orders": _csv(ORDER_HEAD, orders), "customers": _csv(CUSTOMER_HEAD, customers),
            "products": _csv(PRODUCT_HEAD, products), "control": _csv(CONTROL_HEAD, control)}


SAMPLES = {
    "messy": "Week 52: a resend, a comma amount, a moved and a new customer",
    "cut": "Export cut off part way",
    "clean": "A clean week",
}
