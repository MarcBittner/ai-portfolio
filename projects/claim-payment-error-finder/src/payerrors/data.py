"""Invented professional claims for one health plan, with the payment errors planted in them."""

from __future__ import annotations

import random

MONTHS = 12
BATCH = 12
TRAIN_END = 9
HOLDOUT = (10, 11)
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# code: (description, contract rate per unit, usual units, most units that make sense)
CODES = {
    "OV-3": ("Office visit, level 3", 92.0, 1, 1),
    "OV-5": ("Office visit, level 5", 211.0, 1, 1),
    "LAB-PANEL": ("Metabolic blood panel", 38.0, 1, 1),
    "LAB-GLU": ("Glucose test (already part of the panel)", 9.0, 1, 2),
    "PT-EX": ("Physical therapy exercise, 15 minutes", 34.0, 3, 6),
    "INF-HR": ("Drug infusion, per hour", 148.0, 2, 5),
    "IMG-CT": ("CT scan with contrast", 410.0, 1, 1),
    "IMG-CTNC": ("CT scan without contrast (already part of the CT with contrast)", 260.0, 1, 1),
    "SURG-KNEE": ("Knee arthroscopy", 1450.0, 1, 1),
    "ANES": ("Anaesthesia, 15 minute units", 61.0, 5, 12),
}
PAIRS = {"LAB-GLU": "LAB-PANEL", "IMG-CTNC": "IMG-CT"}
WEIGHTS = [30, 10, 10, 3, 18, 8, 7, 2, 3, 9]
FIRMS = {"Recovery firm A": 0.22, "Recovery firm B": 0.30}
ERROR_NAMES = {
    "duplicate": "Billed twice",
    "unbundled": "Part billed on top of the whole",
    "units": "Too many units",
    "upcoded": "Visit billed at a higher level",
    "rate": "Paid above the contract rate",
}


def generate(per_month: int = 3200, seed: int = 7) -> tuple[list[dict], dict[str, dict]]:
    """Returns claim rows and, for each claim that is really wrong, its error type and overpaid dollars."""
    rng = random.Random(seed)
    providers = []
    for i in range(160):
        style = rng.random()
        providers.append({"id": f"PR-{i + 100}", "upcodes": style < 0.09, "sloppy": style > 0.88})
    rows: list[dict] = []
    errors: dict[str, dict] = {}
    serial = 100000

    def add(month, member, provider, code, day, units, modifier="", price=None):
        nonlocal serial
        serial += 1
        rate = CODES[code][1]
        allowed = round(units * rate * (price or 1.0), 2)
        row = {"claim_id": f"CL-{serial}", "month": month, "member_id": member, "provider_id": provider, "proc_code": code,
               "modifier": modifier, "service_date": f"2026-{month:02d}-{day:02d}", "units": units, "contract_rate": rate, "paid": allowed}
        rows.append(row)
        return row

    def wrong(row, kind, over):
        errors[row["claim_id"]] = {"kind": kind, "over": round(over, 2)}

    for month in range(1, MONTHS + 1):
        for _ in range(per_month):
            prov = rng.choice(providers)
            member = f"M-{rng.randrange(10000, 34000)}"
            code = rng.choices(list(CODES), WEIGHTS)[0]
            _, rate, usual, most = CODES[code]
            day = rng.randrange(1, 29)
            sloppy = 4.0 if prov["sloppy"] else 1.0
            units = max(1, min(most, int(rng.gauss(usual, max(usual / 3, 0.01)) + 0.5)))
            if code == "OV-3" and rng.random() < (0.55 if prov["upcodes"] else 0.008):
                row = add(month, member, prov["id"], "OV-5", day, 1)
                wrong(row, "upcoded", CODES["OV-5"][1] - CODES["OV-3"][1])
                continue
            if code in PAIRS:
                add(month, member, prov["id"], PAIRS[code], day, 1)
                separate = rng.random() < 0.45
                row = add(month, member, prov["id"], code, day, 1, "59" if separate and rng.random() < 0.9 else "")
                if not separate:
                    wrong(row, "unbundled", row["paid"])
                continue
            if most > 1 and rng.random() < 0.012 * sloppy:
                extra = rng.randrange(2, most + 3)
                row = add(month, member, prov["id"], code, day, units + extra)
                wrong(row, "units", extra * rate)
                continue
            if most > 1 and rng.random() < 0.006:
                add(month, member, prov["id"], code, day, most + rng.randrange(1, 4), "22")
                continue
            if rng.random() < 0.008 * sloppy:
                factor = rng.uniform(1.12, 1.6)
                row = add(month, member, prov["id"], code, day, units, price=factor)
                wrong(row, "rate", row["paid"] - units * rate)
                continue
            if rng.random() < 0.012:
                add(month, member, prov["id"], code, day, units, "22", price=rng.uniform(1.15, 1.4))
                continue
            row = add(month, member, prov["id"], code, day, units)
            if rng.random() < 0.011 * sloppy:
                again = add(month, member, prov["id"], code, day, units, "76" if rng.random() < 0.08 else "")
                wrong(again, "duplicate", again["paid"])
            elif rng.random() < 0.012:
                add(month, member, prov["id"], code, day, units, "76" if rng.random() < 0.9 else "")
    return rows, errors


def recoveries(errors: dict[str, dict], month_of: dict[str, int], seed: int = 11) -> dict[str, str]:
    """Which paid errors an outside recovery firm later found. The rest were only seen in the year-end audit."""
    rng = random.Random(seed)
    odds = {"duplicate": 0.8, "unbundled": 0.6, "units": 0.55, "upcoded": 0.2, "rate": 0.35}
    found = {}
    for claim_id, err in errors.items():
        if month_of[claim_id] < BATCH and rng.random() < odds[err["kind"]]:
            found[claim_id] = rng.choice(list(FIRMS))
    return found
