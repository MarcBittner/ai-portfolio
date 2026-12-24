"""Invented landing tables for an invented garden-supply retailer, in two loads."""
from __future__ import annotations

import hashlib
import random

FIRST = ["Ana", "Ben", "Carla", "Dev", "Elena", "Femi", "Grace", "Hugo", "Ines", "Jonah", "Kira", "Luis", "Mona",
         "Nils", "Omar", "Priya", "Quinn", "Rosa", "Sam", "Tessa", "Uma", "Viktor", "Wren", "Xavi", "Yara", "Zane"]
LAST = ["Alvarez", "Brandt", "Cho", "Dunne", "Ekwueme", "Farrow", "Gill", "Holm", "Iversen", "Joshi", "Kemp", "Lund",
        "Moreau", "Nakamura", "Ortiz", "Petrov", "Quist", "Rahman", "Sato", "Tran", "Ueda", "Vance"]
PAGES = ["/home", "/seeds", "/raised-beds", "/irrigation", "/loyalty", "/checkout", "/workshops"]

TABLES = {
    "salesforce_contacts": "sf_id VARCHAR, first_name VARCHAR, last_name VARCHAR, email VARCHAR, phone VARCHAR, "
                           "loyalty_tier VARCHAR, loaded_at TIMESTAMP",
    "hubspot_contacts": "hs_id VARCHAR, first_name VARCHAR, last_name VARCHAR, email VARCHAR, phone VARCHAR, "
                        "sf_contact_id VARCHAR, email_opt_in BOOLEAN, loaded_at TIMESTAMP",
    "adobe_hits": "hit_id VARCHAR, visitor_id VARCHAR, hit_at TIMESTAMP, page VARCHAR, login_email_sha256 VARCHAR, "
                  "loaded_at TIMESTAMP",
}

LOAD_1 = "2026-03-02 02:00:00"
LOAD_2 = "2026-03-03 02:00:00"


def email_hash(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


def batches() -> tuple[dict, dict]:
    rng = random.Random(11)
    people = []
    names = rng.sample([(f, s) for f in FIRST for s in LAST], 48)
    for i, (first, last) in enumerate(names):
        people.append((first, last, f"{first}.{last}@example.com".lower(), f"612555{1000 + i:04d}"))

    one: dict[str, list] = {t: [] for t in TABLES}
    hit = 0

    def add_hits(batch: list, visitor: str, login: str | None, loaded: str, n: int) -> None:
        nonlocal hit
        for _ in range(n):
            hit += 1
            when = f"{loaded[:8]}{int(loaded[8:10]) - 1:02d} {rng.randrange(8, 22):02d}:{rng.randrange(60):02d}:00"
            batch.append((f"H{hit:05d}", visitor, when, rng.choice(PAGES), login, loaded))

    for i, (first, last, email, phone) in enumerate(people[:40]):
        sf_id = f"003{i:04d}"
        tier = rng.choice(["Seedling", "Grower", "Orchard", None])
        one["salesforce_contacts"].append((sf_id, first, last, email, phone, tier, LOAD_1))
        if i % 4 != 3:
            # Each variation exercises a different match rule.
            if i % 7 == 1:
                row = (first, last, f"{first[0]}{last}@example.net".lower(), f"({phone[:3]}) {phone[3:6]}-{phone[6:]}")
                crm = None
            elif i % 7 == 2:
                row = (first, last, f"{first}{i}@example.org".lower(), None)
                crm = sf_id
            else:
                row = (first, last, f"  {email.upper()} ", None)
                crm = None
            one["hubspot_contacts"].append((f"HS{i:04d}", *row, crm, rng.random() < 0.75, LOAD_1))
        if i % 3 == 0:
            add_hits(one["adobe_hits"], f"ECID-{i:04d}", email_hash(email), LOAD_1, rng.randrange(2, 6))

    def household(n: int, first: str, loaded: str, batch: dict) -> None:
        _, _, _, phone = people[n]
        batch["hubspot_contacts"].append(
            (f"HS9{n:03d}", first, f"{people[n + 1][1]}-Reyes", f"{first}.reyes@example.com".lower(), phone, None,
             True, loaded))

    household(4, "Mateo", LOAD_1, one)
    household(9, "Noor", LOAD_1, one)
    for n, loaded in ((12, LOAD_1),):
        first, last, email, _ = people[n]
        one["hubspot_contacts"].append(
            ("HS8001", "Robin", "Okafor", email, None, None, True, loaded))
    for v in range(6):
        add_hits(one["adobe_hits"], f"ECID-ANON-{v}", None, LOAD_1, 2)

    two: dict[str, list] = {t: [] for t in TABLES}
    for i, (first, last, email, phone) in enumerate(people[40:], start=40):
        two["salesforce_contacts"].append((f"003{i:04d}", first, last, email, phone, None, LOAD_2))
    for i in (0, 4, 8):
        first, last, email, _ = people[i]
        two["hubspot_contacts"].append((f"HS{i:04d}", first, last, email, None, None, False, LOAD_2))
    for i in (1, 6, 42, 45):
        add_hits(two["adobe_hits"], f"ECID-{i:04d}", email_hash(people[i][2]), LOAD_2, 4)
    # Faults the source really produces: a replayed file, a hit with no visitor, a clock set ahead.
    two["adobe_hits"] += [(*row[:5], LOAD_2) for row in one["adobe_hits"][:7]]
    two["adobe_hits"] += [("H90001", None, "2026-03-02 10:00:00", "/seeds", None, LOAD_2),
                          ("H90002", "", "2026-03-02 11:00:00", "/home", None, LOAD_2),
                          ("H90003", "ECID-0001", "2031-01-01 00:00:00", "/checkout", None, LOAD_2)]
    return one, two
