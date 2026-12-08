"""Rows to FHIR resources. Anything that fails a check is quarantined with its reason, never loaded."""

from __future__ import annotations

from .fields import CPT, FIELDS, ICD10, gender, iso_date, money, npi_ok

REQUIRED = ["Patient.identifier", "Patient.birthDate", "Claim.identifier", "Claim.billablePeriod.start",
            "Claim.provider.npi", "Claim.diagnosis.code"]


def missing(mapping: dict[str, str]) -> list[str]:
    return [f for f in REQUIRED if f not in mapping.values()]


def problems(v: dict) -> list[str]:
    out = [f"missing {FIELDS[f][0]}" for f in REQUIRED if not v.get(f)]
    born = iso_date(v.get("Patient.birthDate", ""))
    served = iso_date(v.get("Claim.billablePeriod.start", ""))
    if v.get("Patient.birthDate") and not born:
        out.append("date of birth is not a date")
    if born and served and born > served:
        out.append(f"born {born}, after the service date {served}")
    if (n := v.get("Claim.provider.npi")) and not npi_ok(n):
        out.append(f"NPI {n} fails its check digit")
    if (d := v.get("Claim.diagnosis.code")) and not ICD10.match(d):
        out.append(f"'{d}' is not an ICD-10 code")
    if (c := v.get("Claim.item.productOrService")) and not CPT.match(c):
        out.append(f"'{c}' is not a CPT/HCPCS code")
    return out


def to_fhir(v: dict) -> list[dict]:
    pid = v["Patient.identifier"]
    patient = {"resourceType": "Patient", "id": pid,
               "identifier": [{"system": "urn:plan:member", "value": pid}],
               "name": [{"family": v.get("Patient.name.family"), "given": [v.get("Patient.name.given")]}],
               "birthDate": iso_date(v["Patient.birthDate"])}
    if g := gender(v.get("Patient.gender", "")):
        patient["gender"] = g
    resources = [patient]
    if v.get("Claim.identifier"):
        eob = {"resourceType": "ExplanationOfBenefit", "id": v["Claim.identifier"], "status": "active",
               "use": "claim", "patient": {"reference": f"Patient/{pid}"},
               "billablePeriod": {"start": iso_date(v["Claim.billablePeriod.start"])},
               "provider": {"identifier": {"system": "http://hl7.org/fhir/sid/us-npi",
                                           "value": v["Claim.provider.npi"]}},
               "diagnosis": [{"sequence": 1, "diagnosisCodeableConcept": {"coding": [
                   {"system": "http://hl7.org/fhir/sid/icd-10-cm", "code": v["Claim.diagnosis.code"]}]}}]}
        if c := v.get("Claim.item.productOrService"):
            eob["item"] = [{"sequence": 1, "productOrService": {"coding": [{"code": c}]}}]
        if (t := money(v.get("Claim.total", ""))) is not None:
            eob["total"] = [{"category": {"text": "submitted"}, "amount": {"value": t, "currency": "USD"}}]
        if (p := money(v.get("Claim.payment.amount", ""))) is not None:
            eob["payment"] = {"amount": {"value": p, "currency": "USD"}}
        resources.append(eob)
    return resources


def run(rows: list[dict], mapping: dict[str, str]) -> dict:
    loaded, quarantine = [], []
    for i, row in enumerate(rows, start=2):
        v = {field: row.get(col, "") for col, field in mapping.items()}
        if why := problems(v):
            quarantine.append({"line": i, "claim": v.get("Claim.identifier"), "reasons": why})
        else:
            loaded.extend(to_fhir(v))
    return {"resources": loaded, "quarantine": quarantine, "rows": len(rows),
            "accepted_rows": len(rows) - len(quarantine)}


def from_hl7(message: str) -> list[dict]:
    """HL7 v2 ADT: PID segments to Patient resources."""
    out = []
    for seg in message.replace("\n", "\r").split("\r"):
        f = seg.split("|")
        if f[0] != "PID" or len(f) < 9:
            continue
        family, _, given = f[5].partition("^")
        v = {"Patient.identifier": f[3], "Patient.name.family": family, "Patient.name.given": given,
             "Patient.birthDate": f[7], "Patient.gender": f[8]}
        if iso_date(f[7]) and f[3]:
            out.extend(to_fhir(v))
    return out
