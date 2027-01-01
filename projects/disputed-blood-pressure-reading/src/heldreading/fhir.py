"""FHIR R4 JSON in and out, checked against the models of the fhir.resources library.

The library ships no separate R4 models; its R4B models have the same shape for the resources used here.
"""

import importlib

from .records import Record

LOINC = "http://loinc.org"
UCUM = "http://unitsofmeasure.org"
PANEL, SYSTOLIC, DIASTOLIC = "85354-9", "8480-6", "8462-4"
NUMBERS = "urn:made-up:record-number"
SOURCE = "urn:made-up:source:"
UNITS = {"mm[Hg]": "mm[Hg]", "kPa": "kPa"}


def check(resource: dict) -> dict:
    """Raises if the library rejects the resource."""
    kind = resource["resourceType"]
    model = getattr(importlib.import_module(f"fhir.resources.R4B.{kind.lower()}"), kind)
    model.model_validate(resource)
    return resource


def observation(ident: str, patient: str, source: str, taken: str, code: str, name: str, status="final", version=1):
    return {
        "resourceType": "Observation",
        "id": ident,
        "meta": {"versionId": str(version), "source": SOURCE + source},
        "identifier": [{"system": NUMBERS, "value": ident}],
        "status": status,
        "code": {"coding": [{"system": LOINC, "code": code}], "text": name},
        "subject": {"reference": f"Patient/{patient}"},
        "effectiveDateTime": taken,
    }


def quantity(value: float, unit: str) -> dict:
    return {"value": value, "unit": unit, "system": UCUM, "code": UNITS.get(unit, unit)}


def blood_pressure(patient: str, r: Record, encounter: str | None = None, device: str | None = None) -> dict:
    o = observation(r.number, patient, r.source, r.taken, PANEL, "Blood pressure", r.status, r.version)
    o["component"] = [
        {"code": {"coding": [{"system": LOINC, "code": code}]}, "valueQuantity": quantity(value, r.unit)}
        for code, value in ((SYSTOLIC, r.systolic), (DIASTOLIC, r.diastolic))
    ]
    if encounter:
        o["encounter"] = {"reference": f"Encounter/{encounter}"}
    if device:
        o["device"] = {"reference": f"Device/{device}"}
    return o


def code_of(o: dict) -> str:
    return o["code"]["coding"][0]["code"]


def source_of(o: dict) -> str:
    return o["meta"]["source"].removeprefix(SOURCE)


def read_record(o: dict, emergency: bool) -> Record:
    parts = {p["code"]["coding"][0]["code"]: p["valueQuantity"] for p in o["component"]}
    source = source_of(o)
    return Record(
        source=source,
        number=o["identifier"][0]["value"],
        taken=o["effectiveDateTime"],
        systolic=float(parts[SYSTOLIC]["value"]),
        diastolic=float(parts[DIASTOLIC]["value"]),
        unit=parts[SYSTOLIC]["code"],
        version=int(o["meta"]["versionId"]),
        status=o["status"],
        setting="emergency" if emergency else "home" if source == "home" else "visit",
    )
