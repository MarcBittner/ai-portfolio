"""Invented claim files. Seeded, so every run produces the same rows and totals."""

import random

PERIOD = "2026-11"
CLIENTS = {"northfield": "Northfield Schools plan", "harbor": "Harbor Trades fund", "valley": "Valley Transit plan"}
CANONICAL = ("client", "claim_id", "txn", "member_id", "ndc", "fill_date", "brand_generic", "plan_paid", "note")

FEEDS = {
    "retail": {"title": "Retail switch", "file": "retail_switch_202611.psv", "rows": 420, "seed": 11},
    "card": {"title": "Discount card partner", "file": "card_partner_202611.jsonl", "rows": 140, "seed": 23},
    "mail": {"title": "Mail-order pharmacy", "file": "mail_order_202611.csv", "rows": 180, "seed": 37},
}
# The mail-order vendor renamed this column without telling anyone.
MAIL_RENAMED = {"plan_paid": "amt_plan_paid"}

NDCS = ["00093505698", "68180051303", "00071015523", "00006027731", "00169413013", "59762333001"]
NOTES = [
    "member called, ssn 912-44-{n4} read aloud",
    "DOB 03/14/1961 verified at counter",
    "call back at (555) 010-{n4}",
    "send copy to member{n4}@example.com",
]


def rows(feed: str) -> list[dict]:
    spec = FEEDS[feed]
    rnd = random.Random(spec["seed"])
    clients = list(CLIENTS)
    out: list[dict] = []
    for i in range(spec["rows"]):
        client = rnd.choices(clients, weights=(5, 3, 2))[0]
        generic = rnd.random() < 0.82
        paid = round(rnd.uniform(4, 45) if generic else rnd.uniform(90, 620), 2)
        note = ""
        if rnd.random() < 0.05:
            note = rnd.choice(NOTES).format(n4=f"{rnd.randrange(10000):04d}")
        out.append(
            {
                "client": client,
                "claim_id": f"{feed[0].upper()}{i + 1:05d}",
                "txn": "B1",
                "member_id": f"M{rnd.randrange(100000, 999999)}",
                "ndc": rnd.choice(NDCS),
                "fill_date": f"{PERIOD}-{rnd.randrange(1, 29):02d}",
                "brand_generic": "G" if generic else "B",
                "plan_paid": f"{paid:.2f}",
                "note": note,
            }
        )
    base = list(out)
    for original in rnd.sample(base, len(base) // 30):
        out.append({**original, "txn": "B2", "plan_paid": f"-{original['plan_paid']}", "note": ""})
    if feed == "retail":
        out.extend(dict(r) for r in rnd.sample(base, 4))
        for r, (field, bad) in zip(
            rnd.sample([r for r in base if r["client"] == "northfield"], 3),
            (("ndc", "12345"), ("fill_date", "2027-11-02"), ("member_id", "")),
        ):
            r[field] = bad
    if feed == "mail":
        out = [{MAIL_RENAMED.get(k, k): v for k, v in r.items()} for r in out]
    return out


def declared_totals(feed: str, data: list[dict]) -> tuple[int, float]:
    """What the sender's trailer record claims the file holds."""
    column = MAIL_RENAMED["plan_paid"] if feed == "mail" else "plan_paid"
    return len(data), round(sum(float(r[column]) for r in data), 2)
