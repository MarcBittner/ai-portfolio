"""Writes the invented week in web/src/sample. Each planted error is named where it is made."""
import csv
import random
from pathlib import Path

OUT = Path(__file__).parent.parent / "web/src/sample"
rnd = random.Random(233)

STORES = {"Harbor St": "North", "Elm Ave": "North", "Mill Rd": "North",
          "Airport": "South", "Lakeside": "South", "Union Sq": "South"}
ITEMS = {  # unit, cost, case size, other names, vendor code, invoice text
    "Ground beef": ("lb", 4.60, 40, "beef;patties", "GB8020", "BEEF GRND 80/20 4/10LB"),
    "Chicken wings": ("lb", 2.90, 40, "wings", "CW0608", "CHIX WING JMB 6-8CT 4/10LB"),
    "Salmon": ("lb", 11.50, 10, "salmon fillet", "SF0010", "SALMON FLT ATL 1/10LB"),
    "Bacon": ("lb", 5.20, 15, "", "BC1418", "BACON 14/18 1/15LB"),
    "Fries": ("lb", 1.15, 30, "french fries", "FF0375", "FRY 3/8 SC 6/5LB"),
    "Mozzarella": ("lb", 3.40, 30, "mozz", "MZ0605", "CHEESE MOZZ SHRED 6/5LB"),
    "Avocado": ("each", 0.95, 48, "avocados;avos", "AV0048", "AVOCADO HASS 48CT"),
}
RECIPES = {
    "Classic Burger": {"Ground beef": 0.375, "Fries": 0.3},
    "Bacon Burger": {"Ground beef": 0.375, "Bacon": 0.125, "Fries": 0.3},
    "Wings 10 pc": {"Chicken wings": 1.25},
    "Salmon Plate": {"Salmon": 0.375},
    "Basket of Fries": {"Fries": 0.5},
    "Margherita Pizza": {"Mozzarella": 0.375},
    "Avocado Salad": {"Avocado": 1},
}
SOLD = {
    "Harbor St": [236, 128, 124, 52, 96, 118, 84], "Elm Ave": [188, 104, 110, 44, 88, 104, 72],
    "Mill Rd": [264, 142, 136, 48, 120, 132, 66], "Airport": [222, 136, 92, 38, 142, 96, 108],
    "Lakeside": [174, 92, 98, 72, 84, 124, 90], "Union Sq": [208, 118, 116, 56, 104, 148, 96],
}
DEAL = "Classic Burger Lunch Deal"  # sold on the till, never given a recipe
DEAL_SOLD = {"Lakeside": 48, "Union Sq": 64}
# Food that left without a sale, a waste entry or a paper trail.
GONE = {("Harbor St", "Chicken wings"): 26, ("Lakeside", "Salmon"): 24, ("Union Sq", "Bacon"): 9}
# What the truck really brought that week: (Monday cases, Thursday cases).
CASES = {
    "Harbor St": [(2, 4), (3, 2), (1, 1), (1, 0), (3, 3), (1, 1), (1, 1)],
    "Elm Ave": [(2, 3), (3, 2), (1, 1), (1, 0), (3, 2), (1, 0), (1, 1)],
    "Mill Rd": [(2, 5), (1, 1), (1, 1), (1, 0), (3, 3), (1, 1), (1, 0)],
    "Airport": [(2, 2), (2, 1), (1, 0), (0, 0), (4, 2), (1, 0), (2, 2)],
    "Lakeside": [(1, 2), (2, 1), (3, 2), (2, 0), (2, 2), (1, 1), (1, 1)],
    "Union Sq": [(2, 2), (2, 1), (1, 1), (1, 1), (3, 2), (1, 2), (1, 1)],
}
FIXED_CLOSE = {("Elm Ave", "Chicken wings"): 2, ("Airport", "Avocado"): 144}
MOVED = {("Elm Ave", "Chicken wings"): -80, ("Mill Rd", "Chicken wings"): 80,
         ("Lakeside", "Bacon"): -15, ("Airport", "Bacon"): 15}
WASTE = [("Harbor St", "2026-12-08", "Fries", 4, "dropped"), ("Mill Rd", "2026-12-11", "Mozzarella", 3, "out of date"),
         ("Airport", "2026-12-09", "Avocado", 6, "overripe"), ("Union Sq", "2026-12-12", "Salmon", 1.5, "returned")]
NOTES = [
    ("Harbor St", "2026-12-10", "Thursday truck dropped 3 cases of fries but the driver had no invoice. Called the desk, no answer."),
    ("Harbor St", "2026-12-12", "Two call-outs on the line. Slammed from 6 to 9, wings all night."),
    ("Elm Ave", "2026-12-11", "Sent 2 cases of wings over to Mill Rd before dinner, they were out."),
    ("Mill Rd", "2026-12-11", "Big party of 40 at 7. Ran short on wings until Elm Ave helped us out."),
    ("Lakeside", "2026-12-09", "Walk-in was at 52 this morning. Dumped 10 lb of salmon, tech is booked for Friday."),
    ("Lakeside", "2026-12-12", "Airport asked for 2 cases of beef, told them no, we are tight."),
    ("Union Sq", "2026-12-13", "Inventory done by 11 pm with the new shift lead."),
]


def write(name, header, rows):
    with open(OUT / f"{name}.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def num(x):
    return int(x) if x == int(x) else round(x, 2)


invoices, orders, counts, sales = [], [], [], []
inv_no, order_no = 771180, 5510
for s, (store, wh) in enumerate(STORES.items()):
    received = dict.fromkeys(ITEMS, 0.0)
    for d, day in enumerate(["2026-12-07", "2026-12-10"]):
        inv_no += 4
        order_no += 3
        for i, (item, (unit, cost, case, _, code, text)) in enumerate(ITEMS.items()):
            n = CASES[store][i][d]
            if not n:
                continue
            size = case
            # The North warehouse switched to half-size beef cases on 9 December.
            if item == "Ground beef" and wh == "North" and d == 1:
                size, text = 20, "BEEF GRND 80/20 4/5LB"
            price = round(size * cost * rnd.uniform(0.98, 1.02), 2)
            received[item] += n * size
            missing = store == "Harbor St" and item == "Fries" and d == 1  # came with no invoice
            orders.append([store, f"O-{order_no}{'B' if missing else ''}", day, code, n, "" if missing else inv_no])
            if not missing:
                invoices.append([store, inv_no, day, code, text, n, f"{price:.2f}"])
        if store == "Union Sq" and d == 1:  # keyed by hand after the electronic copy had arrived
            twice = [r for r in invoices if r[1] == inv_no]
            keep = [r for r in twice if r[3] in ("FF0375", "MZ0605", "BC1418", "SF0010", "AV0048", "GB8020", "CW0608")]
            invoices += [[r[0], f"0{r[1]}", "2026-12-11", *r[3:]] for r in keep if r[3] in ("FF0375", "MZ0605")]
            split = [r for r in invoices if r[1] == inv_no and r[3] not in ("FF0375", "MZ0605")]
            for r in split:  # fries and cheese came on their own invoice
                r[1] = inv_no + 1
            for o in orders:
                if o[5] == inv_no and o[3] not in ("FF0375", "MZ0605"):
                    o[5] = inv_no + 1
    for dish, n in zip(RECIPES, SOLD[store]):
        sales.append([store, dish, n])
    if store in DEAL_SOLD:
        sales.append([store, DEAL, DEAL_SOLD[store]])
    for item, (unit, cost, case, *_rest) in ITEMS.items():
        need = sum(n * RECIPES[d].get(item, 0) for d, n in zip(RECIPES, SOLD[store]))
        need += DEAL_SOLD.get(store, 0) * RECIPES["Classic Burger"].get(item, 0)
        need += sum(w[3] for w in WASTE if w[0] == store and w[2] == item)
        need += GONE.get((store, item), 0) + need * rnd.uniform(-0.008, 0.014)
        net = received[item] + MOVED.get((store, item), 0) - need
        close = FIXED_CLOSE.get((store, item)) or max(rnd.uniform(0.15, 0.3) * need, 6)
        step = 1 if unit == "each" else 0.5
        close = round(close / step) * step
        opening = round((close - net) / step) * step
        if opening < 3:
            close, opening = close + 5 - opening, 5
        entry = [num(close), unit]
        if (store, item) == ("Airport", "Avocado"):
            entry = [3, "each"]  # three cases, written down as three
        counts.append([store, item, num(opening), unit, *entry])

write("stores", ["store", "warehouse"], STORES.items())
write("items", ["item", "unit", "cost", "case_size", "other_names"], [[k, *v[:4]] for k, v in ITEMS.items()])
write("packs", ["code", "item", "warehouse", "units_per_case", "from"], [[v[4], k, "all", v[2], ""] for k, v in ITEMS.items()])
write("invoices", ["store", "invoice", "date", "code", "description", "cases", "price_per_case"], invoices)
write("orders", ["store", "order", "date", "code", "cases", "invoice"], orders)
write("transfers", ["transfer", "date", "item", "qty", "from_store", "to_store", "sent_posted", "received_posted"],
      [["T-118", "2026-12-12", "Bacon", 15, "Lakeside", "Airport", "yes", "no"]])
write("counts", ["store", "item", "opening_qty", "opening_unit", "closing_qty", "closing_unit"], counts)
write("sales", ["store", "menu_item", "sold"], sales)
write("recipes", ["menu_item", "item", "qty"], [[d, i, q] for d, r in RECIPES.items() for i, q in r.items()])
write("waste", ["store", "date", "item", "qty", "reason"], WASTE)
write("notes", ["note", "store", "date", "text"], [[f"N{i + 1}", *n] for i, n in enumerate(NOTES)])
