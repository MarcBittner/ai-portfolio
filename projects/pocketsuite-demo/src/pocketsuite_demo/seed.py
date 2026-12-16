"""Synthetic data only: invented names, invented prices. One established-ish pro (30 clients, 60
appointments, 12 payments incl. 2 disputes, 1 duplicate event, 1 out-of-order refund, 1 charge whose
webhook never arrived), a second pro whose same-morning charge burst trips the velocity signal, and a
third, established pro with clean signals whose payout is released."""

from __future__ import annotations

from datetime import timedelta

from pocketsuite_demo.engine import DEMO_NOW, SERVICES, Engine, iso, parse

OWNERS = [
    "Imani Brooks", "Soren Halvorsen", "Priya Raman", "Luca Ferreira", "Odette Marchetti", "Kwame Asante",
    "Hana Yoshida", "Declan Murphy", "Zainab Qureshi", "Tomasz Nowak", "Marisol Vega", "Bjorn Lindqvist",
    "Anya Petrov", "Rafael Ortiz", "Nia Okafor", "Casper Dahl", "Leila Haddad", "Wesley Tran",
    "Ingrid Solheim", "Mateo Rossi", "Sade Williams", "Viktor Lang", "Mei Chen", "Oscar Bellamy",
    "Farah Siddiqui", "Jonas Keller", "Aaliyah Grant", "Pavel Novak", "Thea Lund", "Emeka Obi",
    "Rosalind Tate", "Dmitri Volkov", "Noor Aziz", "Gideon Park", "Elodie Laurent", "Cyrus Bahrami",
    "Lena Kowalski", "Noelle Fairbanks", "Idris Mbeki", "Paloma Reyes", "Callum Frost",
]
PETS = [
    "Biscuit", "Juno", "Waffles", "Moose", "Pepper", "Olive", "Tank", "Mochi", "Ziggy", "Clementine",
    "Bruno", "Nugget", "Maple", "Rocco", "Pickles", "Luna", "Gus", "Poppy", "Otis", "Daisy",
    "Winston", "Cleo", "Bear", "Sprout", "Hazel", "Teddy", "Fig", "Ruby", "Murphy", "Pearl",
    "Scout", "Ollie", "Birdie", "Finn", "Willow", "Jasper", "Tilly", "Rex", "Penny", "Domino", "Sage",
]
CYCLE = ["full_groom", "bath_brush", "nail_trim", "deshed", "puppy_intro", "full_groom"]

MARA_PAID = {  # processor flow per seeded payment, keyed by appointment id
    30: "plain", 31: "plain", 32: "dispute", 33: "dispute", 34: "refund", 35: "refund_first",
    36: "duplicate", 37: "plain",
}


def _appt(e: Engine, aid, merchant, client, service, start, status):
    price = SERVICES[service][1]
    e.db.execute(
        "INSERT INTO appointments(id,merchant_id,client_id,service,price_cents,deposit_cents,start_ts,status) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (aid, merchant, client, service, price, price * 25 // 100, iso(start), status),
    )


def _flow(e: Engine, aid: int, flow: str, created, start):
    pay = e.create_charge(aid, f"seed-{aid}", created)
    ref = pay["processor_ref"]
    charge = e.originate(ref, "charge", created)
    if flow == "refund_first":
        e.deliver_signed(e.originate(ref, "refund", created), created)
    e.deliver_signed(charge, created)
    if flow == "duplicate":
        e.deliver_signed(charge, created + timedelta(minutes=2))
    e.complete(aid, start)
    if flow == "refund":
        e.deliver_signed(e.originate(ref, "refund", start), start)
    if flow == "dispute":
        e.deliver_signed(e.originate(ref, "dispute", start + timedelta(days=6)), start + timedelta(days=6))


def load(e: Engine) -> None:
    with e.lock:
        e.db.executemany("INSERT INTO merchants VALUES(?,?,?,?,?)", [
            (1, "Mara Okonkwo-Reyes", "Juniper Lane Mobile Grooming", "2026-11-05", 2),
            (2, "Teodoro Vance", "Copper Kettle Pet Spa", "2026-12-10", 2),
            (3, "Noelle Fairbanks", "Harbor Street Dog Wash", "2025-03-18", 2),
        ])
        for i in range(41):
            e.db.execute("INSERT INTO clients VALUES(?,?,?,?)",
                         (i + 1, 1 if i < 30 else 2 if i < 37 else 3, OWNERS[i], PETS[i]))
        for i in range(1, 41):
            start = DEMO_NOW.replace(hour=9 + i % 6, minute=0) - timedelta(days=41 - i)
            _appt(e, i, 1, (i - 1) % 30 + 1, CYCLE[i % 6], start, "completed" if i not in MARA_PAID else "booked")
        upcoming = {
            41: (5, "2026-12-16T08:30"), 42: (9, "2026-12-16T10:30"), 43: (14, "2026-12-18T13:00"),
            44: (21, "2026-12-19T09:30"),
        }
        for aid in range(41, 61):
            client, start = upcoming.get(aid, ((aid * 7) % 30 + 1, f"2026-12-{17 + (aid - 45) % 13:02d}T1{aid % 6}:00"))
            _appt(e, aid, 1, client, CYCLE[aid % 6], parse(start), "booked")
        for aid, flow in MARA_PAID.items():
            row = e.row("SELECT start_ts FROM appointments WHERE id=?", aid)
            start = parse(row["start_ts"])
            _flow(e, aid, flow, start - timedelta(days=3), start)
        for aid, key, created in (
            (43, "seed-43", "2026-12-13T11:00"),
            (41, "seed-41", "2026-12-14T15:00"),
            (42, "seed-42", "2026-12-14T15:20"),
        ):
            created_dt = parse(created)
            pay = e.create_charge(aid, key, created_dt)
            e.deliver_signed(e.originate(pay["processor_ref"], "charge", created_dt), created_dt)
        e.create_charge(44, "seed-44-webhook-never-arrived", parse("2026-12-14T16:00"))

        for n in range(7):
            aid = 61 + n
            start = DEMO_NOW.replace(hour=5, minute=0) + timedelta(minutes=25 * n)
            _appt(e, aid, 2, 31 + n, ["nail_trim", "bath_brush", "full_groom"][n % 3], start, "booked")
            created = start - timedelta(minutes=20)
            pay = e.create_charge(aid, f"seed-dax-{n}", created)
            e.deliver_signed(e.originate(pay["processor_ref"], "charge", created), created)
            e.complete(aid, start + timedelta(minutes=40))

        for n in range(4):
            aid = 68 + n
            start = DEMO_NOW.replace(hour=9 + n, minute=0) - timedelta(days=2 + n)
            _appt(e, aid, 3, 38 + n, ["full_groom", "bath_brush", "full_groom", "deshed"][n], start, "booked")
            created = start - timedelta(hours=3)
            pay = e.create_charge(aid, f"seed-harbor-{n}", created)
            e.deliver_signed(e.originate(pay["processor_ref"], "charge", created), created)
            e.complete(aid, start)
        e.db.commit()
