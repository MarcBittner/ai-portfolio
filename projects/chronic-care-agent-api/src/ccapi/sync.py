from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any, TypeVar

from .fhir_source import ThirdPartyFhir, TransientError
from .models import LOINC, Patient, Quarantined, Reading


def parse_patient(res: dict[str, Any]) -> Patient:
    cond = next((e["valueString"] for e in res.get("extension", []) if e.get("url") == "condition"), "unspecified")
    return Patient(id=res["id"], name=res["name"][0]["text"], birth_year=int(res["birthDate"][:4]), condition=cond)


def parse_observation(res: dict[str, Any]) -> Reading | Quarantined:
    rid = str(res.get("id", "?"))
    reasons: list[str] = []
    code = (res.get("code", {}).get("coding") or [{}])[0].get("code")
    if code not in LOINC:
        return Quarantined(resource_id=rid, reasons=[f"unsupported code {code}"])
    kind, unit, lo, hi = LOINC[code]
    q = res.get("valueQuantity", {})
    if q.get("unit") != unit:
        reasons.append(f"unit {q.get('unit')} where {unit} is required")
    value = q.get("value")
    if not isinstance(value, int | float) or not lo <= value <= hi:
        reasons.append(f"value {value} outside the plausible range {lo}-{hi}")
    if reasons:
        return Quarantined(resource_id=rid, reasons=reasons)
    pid = res["subject"]["reference"].split("/")[-1]
    return Reading(patient_id=pid, kind=kind, value=float(value), unit=unit,
                   taken=date.fromisoformat(res["effectiveDateTime"][:10]))


T = TypeVar("T")


def with_retries(fn: Callable[[], T], attempts: int = 4, log: list[str] | None = None) -> tuple[T, int]:
    for i in range(1, attempts + 1):
        try:
            return fn(), i
        except TransientError as e:
            if log is not None:
                log.append(f"attempt {i} failed: {e}")
            if i == attempts:
                raise
    raise AssertionError("unreachable")


def sync_patient(src: ThirdPartyFhir, patient_id: str) -> dict[str, Any]:
    log: list[str] = []
    bundle, attempts = with_retries(lambda: src.search_observations(patient_id), log=log)
    patient = parse_patient(src.read_patient(patient_id))
    readings: list[Reading] = []
    held: list[Quarantined] = []
    for entry in bundle["entry"]:
        r = parse_observation(entry["resource"])
        (held if isinstance(r, Quarantined) else readings).append(r)
    return {"patient": patient, "readings": readings, "quarantined": held, "attempts": attempts, "retry_log": log}
