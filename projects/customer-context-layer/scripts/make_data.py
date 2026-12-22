"""Writes the invented bronze data into dbt/seeds. Deterministic: rerun gives the same files."""
import csv
import datetime as dt
import json
import pathlib
import random

R = random.Random(11)
OUT = pathlib.Path(__file__).parent.parent / "dbt" / "seeds"
TODAY = dt.date(2026, 6, 30)
FIRST = ["Katherine", "Michael", "Elizabeth", "William", "Jennifer", "Robert", "Priya", "Daniel", "Sofia", "Marcus",
         "Amara", "Jonathan", "Nadia", "Christopher", "Mei", "Alexander", "Grace", "Samuel", "Leila", "Thomas",
         "Hana", "Andrew", "Olivia", "Victor", "Ingrid", "Rafael", "Tessa", "Owen", "Yusuf", "Clara"]
NICK = {"Katherine": "Kate", "Michael": "Mike", "Elizabeth": "Liz", "William": "Will", "Jennifer": "Jen",
        "Robert": "Rob", "Daniel": "Dan", "Jonathan": "Jon", "Christopher": "Chris", "Alexander": "Alex",
        "Samuel": "Sam", "Thomas": "Tom", "Andrew": "Andy", "Olivia": "Liv"}
LAST = ["Okafor", "Lindqvist", "Marsh", "Delgado", "Iyer", "Novak", "Bright", "Haddad", "Kowalski", "Tanaka",
        "Ferreira", "Whitlock", "Osei", "Brandt", "Castellano", "Mwangi", "Petrov", "Sinclair", "Vance", "Moreau",
        "Quist", "Abbott", "Rahman", "Holloway", "Duarte", "Ekberg", "Fontaine", "Garrity", "Ibsen", "Juarez"]
PRODUCTS = ["Trail Jacket", "Camp Stove", "Down Quilt", "Day Pack", "Rain Shell", "Trekking Poles"]

crm, subs, orders, events, truth = [], [], [], [], []


def day(lo, hi):
    return (TODAY - dt.timedelta(days=R.randint(lo, hi))).isoformat()


def add_truth(record_id, person):
    truth.append({"record_id": record_id, "true_person": person})


def add_crm(person, first, last, email, phone, postcode):
    cid = f"C{len(crm) + 1001}"
    crm.append({"crm_id": cid, "first_name": first, "last_name": last, "email": email, "phone": phone,
                "postcode": postcode, "created_on": day(200, 900)})
    add_truth(f"crm:{cid}", person)


def add_sub(person, first, last, email, postcode, consent):
    sid = f"S{len(subs) + 5001}"
    subs.append({"subscriber_id": sid, "first_name": first, "last_name": last, "email": email, "postcode": postcode,
                 "email_consent": str(consent).lower(), "updated_on": day(1, 400)})
    add_truth(f"esp:{sid}", person)


def add_order(person, email, phone, amount, lo=1, hi=300):
    oid = f"O{len(orders) + 9001}"
    orders.append({"order_id": oid, "email": email, "phone": phone, "amount": amount, "ordered_on": day(lo, hi)})
    add_truth(f"order:{oid}", person)


def add_event(device, email, kind, product, when):
    body = {"device": {"id": device}, "event": {"type": kind, "item": {"name": product}}, "ts": when}
    if email:
        body["user"] = {"email": email}
    events.append({"event_id": f"E{len(events) + 1}", "payload": json.dumps(body, separators=(",", ":"))})


def device_truth(device, person):
    add_truth(f"web:{device}", person)


used = set()
for n in range(150):
    while True:
        first, last = R.choice(FIRST), R.choice(LAST)
        if (first, last) not in used:
            break
    used.add((first, last))
    person = f"P{n:03d}"
    postcode = f"{R.randint(10000, 99999)}"
    email = f"{first}.{last}{n}@example.com".lower()
    phone = f"+1 (555) {R.randint(200, 999)}-{R.randint(1000, 9999)}"
    add_crm(person, first, last, email, phone, postcode)
    consent = R.random() < 0.72
    style = n % 10
    if style < 4:
        add_sub(person, first, last, email.replace("@", "+news@").upper() if style == 1 else email, postcode, consent)
    elif style in (4, 5):
        # A second address the CRM has never seen: only name and postcode can join it.
        add_sub(person, NICK.get(first, first), last, f"{NICK.get(first, first)}{n}@mail.example.net".lower(),
                postcode, consent)
    elif style == 6:
        typo = first[:-1] if len(first) > 4 else first
        add_sub(person, typo, last, f"{last}.{n}@post.example.org".lower(), postcode, consent)
    elif style == 7:
        add_sub(person, first[0], last, f"{first[0]}{last}{n}@mail.example.net".lower(), postcode, consent)
    else:
        add_sub(person, first, last, email, postcode, consent)
    for _ in range(R.choice([0, 1, 1, 2, 3])):
        by_phone = R.random() < 0.3
        add_order(person, "" if by_phone else email, "".join(ch for ch in phone if ch.isdigit())[-10:] if by_phone
                  else "", R.choice([49, 79, 129, 189, 249, 320]))
    if R.random() < 0.6:
        device = f"dev-{n:03d}"
        device_truth(device, person)
        add_event(device, email, "login", "", day(20, 60))
        item = R.choice(PRODUCTS)
        add_event(device, None, "add_to_cart" if R.random() < 0.55 else "view", item, day(0, 15))

# Shared family tablets: two logins on one device must not join the two people.
for k in range(6):
    a, b = crm[k * 7], crm[k * 7 + 3]
    device = f"tablet-{k}"
    add_event(device, a["email"], "login", "", day(10, 30))
    add_event(device, b["email"], "login", "", day(1, 9))
    add_event(device, None, "add_to_cart", R.choice(PRODUCTS), day(0, 5))
    device_truth(device, f"SHARED{k}")

# Parent and child with the same name at the same address: looks like a match, is not.
for k in range(5):
    base = crm[k * 11 + 2]
    add_sub(f"JR{k}", base["first_name"], base["last_name"], f"{base['first_name']}.jr{k}@mail.example.net".lower(),
            base["postcode"], True)

nick = [{"formal": k.lower(), "short": v.lower()} for k, v in NICK.items()]
for name, rows in [("crm_contacts", crm), ("email_subscribers", subs), ("orders", orders), ("web_events", events),
                   ("eval_truth", truth), ("nicknames", nick)]:
    with open(OUT / f"{name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(name, len(rows))
