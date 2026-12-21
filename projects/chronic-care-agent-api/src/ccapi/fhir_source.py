from __future__ import annotations

from typing import Any

PATIENTS: dict[str, dict[str, Any]] = {
    "pt-101": {"name": "Alex Moreno", "birth_year": 1962, "condition": "type 2 diabetes"},
    "pt-102": {"name": "Priya Raman", "birth_year": 1979, "condition": "type 2 diabetes"},
    "pt-103": {"name": "Sam Whitfield", "birth_year": 1955, "condition": "type 2 diabetes and hypertension"},
}


def _obs(oid: str, pid: str, loinc: str, value: float, unit: str, day: str) -> dict[str, Any]:
    return {"resourceType": "Observation", "id": oid, "status": "final", "subject": {"reference": f"Patient/{pid}"},
            "code": {"coding": [{"system": "http://loinc.org", "code": loinc}]},
            "valueQuantity": {"value": value, "unit": unit}, "effectiveDateTime": day}


OBSERVATIONS: dict[str, list[dict[str, Any]]] = {
    "pt-101": [_obs("o1", "pt-101", "4548-4", 7.1, "%", "2026-11-02"), _obs("o2", "pt-101", "2339-0", 142, "mg/dL", "2026-12-14"),
               _obs("o3", "pt-101", "4548-4", 6.9, "%", "2026-12-10")],
    "pt-102": [_obs("o4", "pt-102", "4548-4", 9.4, "%", "2026-12-08"), _obs("o5", "pt-102", "2339-0", 231, "mg/dL", "2026-12-15"),
               _obs("o6", "pt-102", "2339-0", 48, "mg/dL", "2026-12-16")],
    "pt-103": [_obs("o7", "pt-103", "8480-6", 168, "mmHg", "2026-12-12"), _obs("o8", "pt-103", "2339-0", 118, "mg/dL", "2026-12-15"),
               _obs("o9", "pt-103", "2339-0", 5000, "mg/dL", "2026-12-16"),
               {"resourceType": "Observation", "id": "o10", "status": "final", "subject": {"reference": "Patient/pt-103"},
                "code": {"coding": [{"system": "http://loinc.org", "code": "2339-0"}]},
                "valueQuantity": {"value": 110, "unit": "mmol/L"}, "effectiveDateTime": "2026-12-16"}],
}


class TransientError(Exception):
    pass


class ThirdPartyFhir:
    """Stands in for an external EHR's FHIR endpoint. Every `fail_every`-th call per patient fails first, like a flaky upstream."""

    def __init__(self, fail_first: int = 2) -> None:
        self.fail_first = fail_first
        self.calls: dict[str, int] = {}

    def reset(self) -> None:
        self.calls.clear()

    def search_observations(self, patient_id: str) -> dict[str, Any]:
        if patient_id not in PATIENTS:
            raise KeyError(patient_id)
        n = self.calls.get(patient_id, 0) + 1
        self.calls[patient_id] = n
        if patient_id == "pt-102" and n <= self.fail_first:
            raise TransientError("503 from upstream")
        return {"resourceType": "Bundle", "type": "searchset",
                "entry": [{"resource": r} for r in OBSERVATIONS[patient_id]]}

    def read_patient(self, patient_id: str) -> dict[str, Any]:
        p = PATIENTS[patient_id]
        return {"resourceType": "Patient", "id": patient_id, "name": [{"text": p["name"]}],
                "birthDate": f"{p['birth_year']}-01-01", "extension": [{"url": "condition", "valueString": p["condition"]}]}
