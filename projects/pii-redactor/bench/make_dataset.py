"""Regenerate dataset.jsonl: synthetic records with gold entity spans.

Seeded, so the file is reproducible: ``python bench/make_dataset.py``. Every
value is fabricated (reserved/example domains, 555 numbers, test card and
IBAN numbers); no real person's data is used.
"""

import json
import random
from pathlib import Path

rng = random.Random(20261207)

FIRST = ["alice", "bob", "carol", "dave", "erin", "frank", "grace", "heidi", "ivan",
         "judy", "mallory", "niaj", "olivia", "peggy", "rupert", "sybil", "trent"]
LAST = ["smith", "jones", "lee", "garcia", "novak", "khan", "rossi", "meyer", "tanaka"]
DOMAINS = ["example.com", "example.org", "mail.example.net", "corp.example.co", "test.example.io"]
STREETS = ["Maple", "Oak", "Cedar", "Pine", "Elm", "Washington", "Lake", "Hill", "Sunset"]
SUFFIX = ["Street", "St", "Avenue", "Ave", "Road", "Rd", "Boulevard", "Blvd", "Lane", "Drive", "Court", "Way"]


def luhn_complete(prefix: str, length: int) -> str:
    body = prefix + "".join(str(rng.randrange(10)) for _ in range(length - len(prefix) - 1))
    for check in "0123456789":
        digits = body + check
        total = 0
        for i, ch in enumerate(reversed(digits)):
            d = int(ch)
            if i % 2 == 1:
                d = d * 2 - 9 if d * 2 > 9 else d * 2
            total += d
        if total % 10 == 0:
            return digits
    raise AssertionError


def iban(country: str, bban_len: int, letters: int) -> str:
    bban = "".join(rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(letters))
    bban += "".join(str(rng.randrange(10)) for _ in range(bban_len - letters))
    digits = "".join(str(int(c, 36)) for c in bban + country + "00")
    return f"{country}{98 - int(digits) % 97:02d}{bban}"


def email():
    return f"{rng.choice(FIRST)}.{rng.choice(LAST)}{rng.randrange(100)}@{rng.choice(DOMAINS)}"


def phone():
    a, b, c = rng.randrange(201, 990), 555, rng.randrange(1000, 9999)
    return rng.choice([f"({a}) {b}-{c}", f"{a}-{b}-{c}", f"{a}.{b}.{c}", f"+1 {a} {b} {c}",
                       f"1-{a}-{b}-{c}"])


def phone_intl():
    return rng.choice(["+44 20 7946 0958", "+49 30 901820", "+33 1 42 68 53 00",
                       "+81 3 1234 5678", "07700 900123", "+61 2 9374 4000"])


def ssn():
    return f"{rng.randrange(100, 899)}-{rng.randrange(10, 99)}-{rng.randrange(1000, 9999)}"


def card():
    n = luhn_complete(rng.choice(["4", "51", "37", "6011"]), rng.choice([16, 16, 15]))
    if len(n) == 15:
        return rng.choice([n, f"{n[:4]} {n[4:10]} {n[10:]}"])
    return rng.choice([n, f"{n[:4]} {n[4:8]} {n[8:12]} {n[12:]}", f"{n[:4]}-{n[4:8]}-{n[8:12]}-{n[12:]}"])


def ip():
    return ".".join(str(rng.randrange(1, 255)) for _ in range(4))


def iban_v():
    return rng.choice([lambda: iban("GB", 18, 4), lambda: iban("DE", 18, 0),
                       lambda: iban("FR", 23, 0), lambda: iban("NL", 14, 4),
                       lambda: iban("ES", 20, 0)])()


def street():
    return f"{rng.randrange(1, 9999)} {rng.choice(STREETS)} {rng.choice(SUFFIX)}"


def street_hard():
    return rng.choice(["Baker Street 221", "12 rue de la Paix", "45 oak lane",
                       "300 North Main Street", "7 Elm Terrace", "PO Box 4417"])


GEN = {"EMAIL": email, "PHONE": phone, "SSN": ssn, "CREDIT_CARD": card, "IP_ADDRESS": ip,
       "IBAN": iban_v, "STREET_ADDRESS": street}

TEMPLATES = [
    "Please contact me at {0} about the invoice.",
    "Customer record: {0}, follow up on Monday.",
    "My details are {0} and {1}.",
    "Ticket #4821 opened by {0} (also reachable at {1}).",
    "Shipping to {0}; billing contact {1}.",
    "Login from {0} flagged, user {1}.",
    "On file: {0} / {1} / {2}.",
    "Refund the order to {0}. Questions? {1}",
    "hey it's me, {0} -- or try {1} if that bounces",
    "Wire to {0} and confirm by phone on {1}.",
    "Applicant provided {0}, {1} and {2} on the form.",
    "Server log: request from {0} for user {1}",
]
NEG = [
    "The meeting is on 12/07/2026 at 3 pm in room 204.",
    "Order number 4821-77-1234 shipped yesterday.",
    "Our API is at version 2.14.0 and build 1.2.3.4567.",
    "Total: $1,234.56 due in 30 days.",
    "Call the number on the back of your card.",
    "Part no. 555-12-3456A is back-ordered.",
    "Send the invoice to the accounts team.",
    "Tracking id 9400111899223344556677 is in transit.",
    "The card ending 4242 was declined.",
    "Use IP ranges like 10.0.0.x for the lab network.",
    "Timestamp 2026-12-07T10:15:30Z logged.",
    "Zip 94107, floor 3, suite 200.",
    "Reference 1234 5678 9012 3456 failed checksum.",
    "Coordinates 37.7749, -122.4194 were recorded.",
    "Hex colour #ff00ff and ratio 16:9.",
    "Release 999.300.1.1 is not a valid address.",
    "Account 0000 0000 0000 0000 is a placeholder.",
    "Meet at the corner of 5th and Main.",
    "The quarterly report is attached.",
    "She scored 98-76-5432 in the three rounds.",
]


def build():
    records = []
    types = list(GEN)
    for i in range(170):
        tmpl = TEMPLATES[i % len(TEMPLATES)]
        n = tmpl.count("{")
        chosen = [types[(i + k * 3) % len(types)] if k else types[i % len(types)] for k in range(n)]
        if rng.random() < 0.15:
            chosen[0] = rng.choice(["PHONE", "STREET_ADDRESS"])
        vals = []
        for t in chosen:
            if t == "PHONE" and rng.random() < 0.2:
                vals.append((t, phone_intl()))
            elif t == "STREET_ADDRESS" and rng.random() < 0.3:
                vals.append((t, street_hard()))
            else:
                vals.append((t, GEN[t]()))
        text, ents, pos = "", [], 0
        for k, part in enumerate(tmpl.split("{")):
            if k == 0:
                text += part
                continue
            idx, rest = part.split("}", 1)
            t, v = vals[int(idx)]
            ents.append({"type": t, "start": len(text), "end": len(text) + len(v)})
            text += v + rest
        records.append({"text": text, "entities": ents})
    for neg in NEG:
        records.append({"text": neg, "entities": []})
    return records


if __name__ == "__main__":
    out = Path(__file__).with_name("dataset.jsonl")
    out.write_text("".join(json.dumps(r) + "\n" for r in build()))
    print(f"wrote {out} ({len(build())} records)")
