"""Writes the invented client: accounts, catalogue and 360 emailed orders with what the sales desk entered.

Run from the project folder: python tools/make_cases.py
The recorded model answers in recorded.json belong to exactly this output, so a change here needs a new recording.
"""
import json
import random
from calendar import monthrange
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src/stepbench/data"
R = random.Random(411)

ACCOUNTS = [  # id, name, domain, people (name, address local part), weight
    ("C-1001", "Brightwater Heating", "brightwater.example", ["Jo Tait", "Sam Orme"], 20),
    ("C-1002", "Kessel Bathrooms", "kessel.example", ["Mia Kessel", "Robin Vane"], 11),
    ("C-1003", "Oakham Mechanical Leeds", "oakham.example", ["Ali Crewe"], 8),
    ("C-1004", "Oakham Mechanical York", "oakham.example", ["Dana Pell"], 8),
    ("C-1005", "Tidewell Property Care", "tidewell.example", ["Lee Hobbs", "Noor Sands"], 10),
    ("C-1006", "Larkfield Schools Trust", "larkfield.example", ["Chris Dunmore"], 7),
    ("C-1007", "Penrose Plumbing", "postbox.example", ["Alex Penrose"], 8),
    ("C-1008", "Marlow Kitchens", "marlowkitchens.example", ["Kim Marlow"], 8),
    ("C-1009", "Stanmoor Housing", "stanmoor.example", ["Pat Quill", "Toni Beck"], 9),
    ("C-1010", "Fenwick Gas Services", "fenwickgas.example", ["Ash Fenwick"], 9),
    ("C-1011", "Ridgeway Builders", "ridgeway.example", ["Max Ridge"], 8),
    ("C-1012", "Calder Site Services", "calder.example", ["Jude Calder"], 8),
    ("C-1013", "Harlow Retail Fit-out", "harlowfitout.example", ["Casey Lindt"], 14),
]
FAMILIES = [  # prefix, words, sizes, box
    ("CE", "{} mm copper elbow", (15, 22, 28), 25), ("BE", "{} mm brass elbow", (15, 22), 20),
    ("PE", "{} mm push-fit elbow", (15, 22), 10), ("CT", "{} mm copper tee", (15, 22, 28), 20),
    ("PT", "{} mm push-fit tee", (15, 22), 10), ("CC", "{} mm copper coupling", (15, 22, 28), 50),
    ("PC", "{} mm plastic pipe clip", (15, 22), 100), ("HC", "{} mm hinged pipe clip", (15, 22), 50),
    ("BV", "{} mm lever ball valve", (15, 22, 28), 10), ("IV", "{} mm chrome isolating valve", (15, 22), 10),
    ("IB", "{} mm brass isolating valve", (15, 22), 10), ("DV", "{} mm drain valve", (15, 22), 10),
]
ITEMS = {f"{p}-{s}": (w.format(s), box) for p, w, sizes, box in FAMILIES for s in sizes}
ITEMS |= {"RD-2215": ("22 to 15 mm copper reducer", 25), "FW-12": ("1/2 inch fibre washer", 100),
          "FW-34": ("3/4 inch fibre washer", 100), "TF-12": ("12 mm thread tape", 12)}
CODES = [c for c in ITEMS if c not in ("BV-15", "IV-15")]
MONTHS = [(2026, 10), (2026, 11), (2026, 12)]
NUM = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 8: "eight", 10: "ten"}


def workday(d):
    while d.weekday() > 4:
        d += timedelta(1)
    return d


def when(received, acct):
    """The words in the email and the date the desk entered."""
    target = workday(received + timedelta(R.randint(3, 16)))
    if acct == "C-1013":  # the new customer writes month first
        return f"{target.month}/{target.day}", target
    k = R.random()
    if k < .30:
        return target.strftime("%d/%m/%Y"), target
    if k < .48:
        return f"{target.day}/{target.month}", target
    if k < .70:
        return f"{target.day} {target:%B}", target
    if k < .82:
        return "", None
    monday = received - timedelta(received.weekday())
    pick = R.randrange(5)
    if pick == 0:
        d = monday + timedelta(7 + R.randrange(5))
        return f"{d:%A} of next week", d
    if pick == 1:
        return "the end of next week", monday + timedelta(11)
    if pick == 2:
        return "tomorrow", received + timedelta(1)
    if pick == 3:
        last = date(received.year, received.month, monthrange(received.year, received.month)[1])
        while last.weekday() > 4:
            last -= timedelta(1)
        return "the last working day of this month", last
    d = workday(received + timedelta(14))
    return "two weeks from today", d


def quantity(box):
    """Words for the amount, pieces."""
    k = R.random()
    n = R.choice([1, 2, 3, 4, 5, 6, 8, 10])
    if k < .40:
        return f"{n} box{'es' if n > 1 else ''}", n * box
    if k < .74:
        p = R.choice([12, 18, 20, 24, 30, 36, 40, 50, 60, 75, 80])
        return R.choice([f"{p} x", f"{p} pcs", f"{p} off"]), p
    if k < .88:
        return f"{NUM[n]} box{'es' if n > 1 else ''}", n * box
    if k < .92:
        return "a dozen", 12
    if k < .95:
        return "half a box", box // 2
    pack = R.choice([5, 10, 20])
    return f"{max(n, 2)} packs of {pack}", max(n, 2) * pack


def one_line(acct):
    """Words for the item, code entered, code written (or empty)."""
    code = R.choice(CODES)
    if acct == "C-1001" and R.random() < .55:
        code = "BV-15"
    elif acct in ("C-1002", "C-1010", "C-1005") and R.random() < .30:
        code = "BV-15"
    elif R.random() < .04:
        code = "IV-15"
    words, _ = ITEMS[code]
    k = R.random()
    if k < .74:
        written = code if R.random() < .85 else code.replace("-", R.choice(["", " "]))
        text = written if R.random() < .6 or acct == "C-1001" else f"{written} {words}"
    elif k < .95:
        text = words if R.random() < .6 else {
            "push-fit": words.replace("push-fit", "plastic push fit"), "copper": words.replace(" mm", "mm"),
        }.get(words.split()[2] if len(words.split()) > 2 else "", words)
    else:
        text, code = R.choice([("of the same valves as last time", "BV-22"), ("of the usual clips", "PC-15"),
                               ("of the elbows we had in spring", "CE-22")])
    # Brightwater's fitters order from a list two years old: the code BV-15 on it is today's IV-15.
    settled = "IV-15" if acct == "C-1001" and k < .74 and code == "BV-15" else code
    return text, settled


def email(i, batch, received):
    pool = [a for a in ACCOUNTS if a[0] != "C-1013" or batch]
    aid, name, domain, people, _ = R.choices(pool, [a[4] for a in pool])[0]
    person = R.choice(people)
    sender = f"{person.lower().replace(' ', '.')}@{domain}"
    sign, note, settled_account = f"{person}\n{name}", "", aid
    k = R.random()
    if k < .07 and aid != "C-1007":  # a site phone or private mailbox nobody has on file
        who = R.choice(["Billie Marsh", "Drew Cole", "Frankie Stone"])
        sender, sign = f"{who.split()[0].lower()}{R.randint(10, 99)}@postbox.example", f"{who}\n{name}"
    elif k < .12 and aid in ("C-1003", "C-1004"):
        who = R.choice(["Gil Frost", "Uma Raye"])
        sender, sign = f"{who.lower().replace(' ', '.')}@{domain}", f"{who}\n{name}"
    elif k < .20 and aid in ("C-1003", "C-1004"):
        settled_account = "C-1004" if aid == "C-1003" else "C-1003"
        branch = "York" if aid == "C-1003" else "Leeds"
        note = f"Please put this one on the {branch} branch's account, they are short staffed."
    lines = [one_line(aid) for _ in range(R.choice([1, 1, 2]))]
    amounts = [quantity(ITEMS[c][1]) for _, c in lines]
    parts = []
    for (text, _), (q, _) in zip(lines, amounts):
        plain = "box" not in q or q.startswith("half") or text.startswith("of ")
        parts.append(f"{q} {text}" if plain else f"{q} {R.choice(['of ', ''])}{text}")
    n = R.randint(4000, 9899)
    po = R.choice([f"{n}", f"{name[0]}{n}", f"{n}/{R.randint(1, 9)}"])
    label = R.choices(["PO {}", "PO: {}", "P.O. no. {}", "Purchase order {}", "Order number {}", "our ref {}",
                       "{} is our number for this"], [30, 18, 12, 14, 12, 9, 5])[0].format(po)
    if R.random() < .05:
        label += f" (replaces PO {n - R.randint(20, 300)})"
    words, day = when(received, aid)
    by = f"Needed {'by ' if words[0].isdigit() or words.startswith('the ') else ''}{words}." if words else R.choice(["No rush, next van is fine.", "", "As soon as you can please."])
    style = R.randrange(3)
    if style == 0:
        body = "Hi,\n\nPlease send:\n" + "\n".join(f"- {p}" for p in parts) + f"\n\n{label}\n{by}\n"
    elif style == 1:
        body = f"Morning, can you send us {' and '.join(parts)}? {label}. {by}\n"
    else:
        body = f"{label}\n" + "\n".join(parts) + f"\n{by}\n"
    body += (f"{note}\n" if note else "") + f"\nThanks\n{sign}"
    return {"id": f"{'OND'[batch]}-{i + 1:03d}", "batch": batch, "received": received.isoformat(), "from": sender,
            "subject": R.choice(["Order", "Order please", "New order", "Materials for site"]), "body": body,
            "desk": {"customer": settled_account, "po": po, "item": [c for _, c in lines],
                     "quantity": [p for _, p in amounts], "date": day.isoformat() if day else "none"}}


def main():
    cases = []
    for b, (y, m) in enumerate(MONTHS):
        days = [date(y, m, d) for d in range(1, monthrange(y, m)[1] + 1) if date(y, m, d).weekday() < 5]
        got = sorted(R.choice(days) for _ in range(120))
        cases += [email(i, b, d) for i, d in enumerate(got)]
    accounts = [{"id": a, "name": n, "contacts": [f"{p.lower().replace(' ', '.')}@{d}" for p in who]}
                for a, n, d, who, _ in ACCOUNTS]
    items = [{"code": c, "name": w, "box": b} for c, (w, b) in ITEMS.items()]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "client.json").write_text(json.dumps({"accounts": accounts, "items": items}, indent=1) + "\n")
    (OUT / "orders.json").write_text(json.dumps(cases, indent=1) + "\n")


if __name__ == "__main__":
    main()
