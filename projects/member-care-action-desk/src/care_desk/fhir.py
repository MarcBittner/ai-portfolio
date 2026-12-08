"""FHIR R4 subset validator for the resource types the desk reads."""
from __future__ import annotations

from datetime import date

REQUIRED = {
    "Patient": ["id", "birthDate", "gender"],
    "Condition": ["id", "subject", "code"],
    "MedicationDispense": ["id", "status", "subject", "medicationCodeableConcept", "whenHandedOver", "daysSupply"],
    "Encounter": ["id", "status", "class", "subject", "period"],
    "Observation": ["id", "status", "subject", "code", "effectiveDateTime"],
}


def _date_ok(s: object) -> bool:
    try:
        date.fromisoformat(str(s)[:10])
        return True
    except ValueError:
        return False


def validate(bundle: object) -> list[str]:
    if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle":
        return ["not a FHIR Bundle"]
    entries = bundle.get("entry")
    if not isinstance(entries, list) or not all(isinstance(e, dict) and isinstance(e.get("resource"), dict) for e in entries):
        return ["Bundle.entry must be a list of {resource: {...}}"]
    res = [e["resource"] for e in entries]
    patients = [r for r in res if r.get("resourceType") == "Patient"]
    errors = [] if len(patients) == 1 else [f"expected exactly one Patient, found {len(patients)}"]
    ids = {f"Patient/{p.get('id')}" for p in patients}
    for r in res:
        kind = r.get("resourceType")
        if kind not in REQUIRED:
            errors.append(f"unsupported resourceType {kind!r}")
            continue
        where = f"{kind}/{r.get('id', '?')}"
        errors += [f"{where}: missing {f}" for f in REQUIRED[kind] if f not in r]
        if kind != "Patient" and "subject" in r and (r["subject"] or {}).get("reference") not in ids:
            errors.append(f"{where}: subject does not reference the bundle's Patient")
        for f in ("birthDate", "whenHandedOver", "effectiveDateTime"):
            if f in r and not _date_ok(r[f]):
                errors.append(f"{where}: {f} is not a date: {r[f]!r}")
        if "period" in r and not _date_ok((r["period"] or {}).get("start")):
            errors.append(f"{where}: period.start is not a date")
        if "daysSupply" in r:
            v = (r["daysSupply"] or {}).get("value")
            if not isinstance(v, (int, float)) or v <= 0:
                errors.append(f"{where}: daysSupply must be positive")
    return errors
