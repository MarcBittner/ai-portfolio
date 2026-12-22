"""Invented month-end deliveries from three source systems, in three different shapes."""
import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

DELIVERIES = {
    "may": "May month end",
    "june": "June month end",
    "june_short": "June resend, partner file cut off",
}
ZONES = {
    "EARTHQUAKE": [("CA", "Los Angeles Basin"), ("CA", "San Francisco Bay"), ("WA", "Puget Sound"),
                   ("OR", "Portland Metro")],
    "HURRICANE": [("HI", "Oahu"), ("FL", "Tampa Bay"), ("TX", "Gulf Coast")],
    "FLOOD": [("CA", "Sacramento Valley"), ("TX", "Gulf Coast")],
}
STATE_NAMES = {"CA": "California", "WA": "Washington", "OR": "Oregon", "FL": "Florida", "TX": "Texas", "HI": "Hawaii"}
PARTNER_COVER = {"EARTHQUAKE": "EQ", "HURRICANE": "HU", "FLOOD": "FL"}


def _policy(rng, number, prefix):
    peril = rng.choices(list(ZONES), weights=[6, 3, 2])[0]
    state, zone = rng.choice(ZONES[peril])
    effective = date(2025, 7, 1) + timedelta(days=rng.randrange(0, 330))
    value = rng.randrange(350, 2400) * 1000
    premium = round(value * rng.uniform(0.0022, 0.0061), 2)
    return {"id": f"{prefix}-{number}", "peril": peril, "state": state, "zone": zone,
            "effective": effective, "value": value, "premium": premium}


def _book(seed, prefix, count, start):
    rng = random.Random(seed)
    return [_policy(rng, start + i, prefix) for i in range(count)]


def write_delivery(name: str, folder: Path) -> None:
    if name not in DELIVERIES:
        raise KeyError(name)
    june = name != "may"
    folder.mkdir(parents=True, exist_ok=True)
    admin = _book(11, "HO", 420 if june else 390, 10000)
    partner = _book(23, "PB", 260 if june else 232, 50000)

    rng = random.Random(5)
    claims = []
    for n in range(46 if june else 38):
        policy = rng.choice(admin if n % 3 else partner)
        span = max((date(2026, 5 + june, 28) - policy["effective"]).days, 1)
        paid = rng.randrange(0, 180) * 100.0
        claims.append({"id": f"CL-{7000 + n}", "policy_ref": policy["id"],
                       "date_of_loss": str(policy["effective"] + timedelta(days=rng.randrange(0, span))),
                       "status": rng.choice(["open", "open", "closed"]), "paid": paid,
                       "case_reserve": rng.randrange(0, 120) * 100.0})

    totals = {"policy admin": sum(p["premium"] for p in admin), "program partner": sum(p["premium"] for p in partner)}
    sent = partner
    if name == "june":
        # a resent certificate is inside the declared total, so the file still ties out
        sent = partner + [partner[7]]
        totals["program partner"] += partner[7]["premium"]
        sent[31] = {**sent[31], "value": None}
        admin[57] = {**admin[57], "state": "XX"}
        claims.append({"id": "CL-7901", "policy_ref": "HO-99999", "date_of_loss": "2026-06-11",
                       "status": "open", "paid": 0.0, "case_reserve": 42000.0})
        early = admin[3]
        claims.append({"id": "CL-7902", "policy_ref": early["id"],
                       "date_of_loss": str(early["effective"] - timedelta(days=20)),
                       "status": "open", "paid": 8500.0, "case_reserve": 3000.0})
    if name == "june_short":
        sent = partner[:180]

    with open(folder / "policy_admin.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["policy_no", "peril", "state", "zone", "effective", "expiry", "annual_premium", "insured_value"])
        for p in admin:
            start = p["effective"]
            out.writerow([p["id"], p["peril"].title(), p["state"], p["zone"], f"{start:%m/%d/%Y}",
                          f"{start + timedelta(days=365):%m/%d/%Y}", f"{p['premium']:.2f}", p["value"]])
    with open(folder / "partner_bordereau.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["CertificateRef", "Cover", "RiskState", "AccumZone", "Inception",
                      "GrossPremiumCents", "TotalInsuredValue"])
        for p in sent:
            out.writerow([p["id"], PARTNER_COVER[p["peril"]], STATE_NAMES.get(p["state"], p["state"]), p["zone"],
                          str(p["effective"]), round(p["premium"] * 100), p["value"] or ""])
    (folder / "claims.jsonl").write_text("".join(json.dumps(c) + "\n" for c in claims))
    with open(folder / "control_totals.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["source_system", "premium_total"])
        for source, total in totals.items():
            out.writerow([source, f"{total:.2f}"])
