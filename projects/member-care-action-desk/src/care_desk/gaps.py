"""Care gaps, computed by code from the bundle. The model never decides whether a gap exists."""
from __future__ import annotations

from datetime import date, timedelta

from .data import AS_OF


def _resources(bundle: dict, kind: str) -> list[dict]:
    return [e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == kind]


def _day(s: str) -> date:
    return date.fromisoformat(s[:10])


def pdc(fills: list[dict], window: int = 180) -> float:
    """Proportion of days covered from the first fill in the window to AS_OF."""
    start = AS_OF - timedelta(days=window)
    inwin = sorted((f for f in fills if start <= _day(f["whenHandedOver"]) <= AS_OF), key=lambda f: f["whenHandedOver"])
    if not inwin:
        return 0.0
    first = _day(inwin[0]["whenHandedOver"])
    covered: set[date] = set()
    for f in inwin:
        d = _day(f["whenHandedOver"])
        for _ in range(int(f["daysSupply"]["value"])):
            while d in covered:
                d += timedelta(days=1)
            covered.add(d)
            d += timedelta(days=1)
    span = (AS_OF - first).days
    return round(len([d for d in covered if d < AS_OF]) / span, 2) if span else 1.0


def find_gaps(bundle: dict, tenant: dict) -> list[dict]:
    patient = _resources(bundle, "Patient")[0]
    age = (AS_OF - _day(patient["birthDate"])).days // 365
    gaps: list[dict] = []
    by_drug: dict[str, list[dict]] = {}
    for f in _resources(bundle, "MedicationDispense"):
        by_drug.setdefault(f["medicationCodeableConcept"]["text"], []).append(f)
    for drug, fills in by_drug.items():
        value = pdc(fills)
        if value < tenant["pdc_threshold"]:
            gaps.append({"type": "adherence", "evidence": f"{drug}: {value:.0%} of days covered, plan bar {tenant['pdc_threshold']:.0%}", "refs": [f["id"] for f in fills]})
    obs = _resources(bundle, "Observation")

    def last(loinc: str) -> int | None:
        days = [(AS_OF - _day(o["effectiveDateTime"])).days for o in obs if o["code"]["coding"][0]["code"] == loinc]
        return min(days) if days else None

    if any(c["code"]["coding"][0]["code"].startswith("E11") for c in _resources(bundle, "Condition")):
        n = last("4548-4")
        if n is None or n > 365:
            gaps.append({"type": "a1c_overdue", "evidence": "no A1c result" if n is None else f"last A1c {n} days ago", "refs": ["4548-4"]})
    if patient["gender"] == "female" and 50 <= age <= 74:
        n = last("24606-6")
        if n is None or n > 820:
            gaps.append({"type": "mammogram_overdue", "evidence": "no screening on record" if n is None else f"last screening {n} days ago", "refs": ["24606-6"]})
    encounters = _resources(bundle, "Encounter")
    for e in encounters:
        if e["class"]["code"] != "EMER":
            continue
        start = _day(e["period"]["start"])
        followed = any(x["class"]["code"] == "AMB" and 0 <= (_day(x["period"]["start"]) - start).days <= 7 for x in encounters)
        if (AS_OF - start).days <= 30 and not followed:
            gaps.append({"type": "ed_followup", "evidence": f"emergency visit {(AS_OF - start).days} days ago, no follow-up", "refs": [e["id"]]})
    return gaps
