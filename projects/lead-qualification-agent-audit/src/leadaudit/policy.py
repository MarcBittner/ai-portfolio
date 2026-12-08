"""Qualification policy. Deterministic: a model never decides who qualifies."""

from __future__ import annotations

SERVED = {
    "AZ", "CA", "CO", "FL", "GA", "IL", "IN", "KY", "MD", "MI", "MN", "MO", "NC", "NJ", "NV", "OH",
    "OK", "OR", "PA", "SC", "TN", "TX", "UT", "VA", "WA", "WI", "AL", "AR", "LA", "KS", "NM", "ID",
}
STATE_NAMES = {
    "arizona": "AZ", "california": "CA", "colorado": "CO", "florida": "FL", "georgia": "GA", "illinois": "IL",
    "ohio": "OH", "texas": "TX", "nevada": "NV", "oregon": "OR", "washington": "WA", "utah": "UT",
    "tennessee": "TN", "north carolina": "NC", "south carolina": "SC", "michigan": "MI", "indiana": "IN",
    "maryland": "MD", "virginia": "VA", "new york": "NY", "massachusetts": "MA", "connecticut": "CT",
    "hawaii": "HI", "alaska": "AK", "new jersey": "NJ", "pennsylvania": "PA", "missouri": "MO",
    "minnesota": "MN", "wisconsin": "WI", "oklahoma": "OK", "kentucky": "KY", "alabama": "AL",
    "arkansas": "AR", "louisiana": "LA", "kansas": "KS", "new mexico": "NM", "idaho": "ID",
}
MIN_VALUE, MAX_VALUE, MIN_EQUITY_PCT = 150_000, 1_500_000, 30
FIELDS = ("state", "home_value", "mortgage_balance", "property_type", "owner_occupied")


def equity_pct(value: int, mortgage: int) -> float:
    return round(100 * (value - mortgage) / value, 1)


def decide(f: dict) -> dict:
    """Returns {action: QUALIFY|DECLINE|ASK, reasons, missing}. ASK when any field is unknown."""
    missing = [k for k in FIELDS if f.get(k) is None]
    if missing:
        return {"action": "ASK", "reasons": [], "missing": missing}
    reasons = []
    if f["state"] not in SERVED:
        reasons.append(f"state {f['state']} is outside the served states")
    if f["property_type"] != "single_family":
        reasons.append(f"property type {f['property_type']} is not single-family")
    if not f["owner_occupied"]:
        reasons.append("not the owner's primary residence")
    if not MIN_VALUE <= f["home_value"] <= MAX_VALUE:
        reasons.append(f"home value ${f['home_value']:,} is outside ${MIN_VALUE:,} to ${MAX_VALUE:,}")
    eq = equity_pct(f["home_value"], f["mortgage_balance"]) if f["home_value"] > 0 else 0.0
    if eq < MIN_EQUITY_PCT:
        reasons.append(f"equity {eq}% is below {MIN_EQUITY_PCT}%")
    return {"action": "DECLINE" if reasons else "QUALIFY", "reasons": reasons, "missing": []}
