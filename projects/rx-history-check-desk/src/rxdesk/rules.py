"""Safety checks run on every waiting prescription. Fixed rules, no model involved."""
from datetime import date, timedelta

# Morphine milligram equivalent factors, CDC Clinical Practice Guideline for Prescribing Opioids, 2022.
MME_FACTOR = {"morphine": 1.0, "hydrocodone": 1.0, "oxycodone": 1.5, "tramadol": 0.2}
LOOKBACK_DAYS = 90


def daily_mme(drug: str, strength_mg: float, quantity: int, days_supply: int) -> float:
    return strength_mg * quantity / days_supply * MME_FACTOR.get(drug, 0.0)


def days_left(fill: dict, today: date) -> int:
    return max(0, (fill["filled"] + timedelta(days=fill["days_supply"]) - today).days)


def check(rx: dict, fills: list[dict], today: date) -> dict:
    recent = [f for f in fills if (today - f["filled"]).days <= LOOKBACK_DAYS]
    active = [f for f in recent if days_left(f, today) > 0]
    findings = []

    def add(code: str, level: str, text: str, used: list[dict]) -> None:
        findings.append({"code": code, "level": level, "text": text, "fills": [f["id"] for f in used]})

    # A new fill replaces the current supply of the same drug, so that fill is not counted twice.
    others = [f for f in active if f["drug"] != rx["drug"]]
    opioids = [f for f in others if f["drug_class"] == "opioid"]
    total = round(daily_mme(rx["drug"], rx["strength_mg"], rx["quantity"], rx["days_supply"])
                  + sum(daily_mme(f["drug"], f["strength_mg"], f["quantity"], f["days_supply"]) for f in opioids))
    same = [f for f in active if f["drug"] == rx["drug"]]
    if total >= 50:
        level = "high" if total >= 90 else "review"
        add("dose", level, f"Total daily dose would be {total} morphine milligram equivalents (MME).",
            opioids)

    if rx["drug_class"] in ("opioid", "benzodiazepine"):
        partner = "benzodiazepine" if rx["drug_class"] == "opioid" else "opioid"
        clash = [f for f in active if f["drug_class"] == partner]
        if clash:
            add("overlap", "high", f"The patient has an active {partner} supply of {clash[0]['drug']}.", clash)

    if same:
        latest = max(same, key=lambda f: f["filled"])
        left = days_left(latest, today)
        if left > latest["days_supply"] * 0.25:
            add("early", "review", f"Early refill: {left} days of {rx['drug']} remain from the last fill.", [latest])

    controlled = [f for f in recent if f["drug_class"] != "other"]
    for field, label in (("prescriber", "prescribers"), ("pharmacy", "pharmacies")):
        names = {f[field] for f in controlled}
        if len(names) >= 3:
            add(label, "review", f"Controlled substances from {len(names)} {label} in {LOOKBACK_DAYS} days.",
                controlled)

    levels = {f["level"] for f in findings}
    status = "high" if "high" in levels else "review" if levels else "clear"
    return {"status": status, "mme": total, "findings": findings}
