"""Synthetic home-health agencies and the visit records their EHRs hold. Nothing here is real data."""
from __future__ import annotations

from typing import Any

SECRET = "whsec_current_8f3a"
STALE_SECRET = "whsec_rotated_2c91"

VISIT_TYPES = {"SN": "skilled_nursing", "PT": "physical_therapy", "OT": "occupational_therapy",
               "HHA": "home_health_aide"}


def fhir(aid: str, patient: str | None, npi: str | None, code: str, start: str, end: str) -> dict[str, Any]:
    actors = []
    if patient:
        actors.append({"actor": {"reference": f"Patient/{patient}"}})
    if npi:
        actors.append({"actor": {"reference": f"Practitioner/{npi}"}})
    return {"resourceType": "Appointment", "id": aid, "status": "booked",
            "serviceType": [{"coding": [{"code": code}]}], "start": start, "end": end, "participant": actors}


def hl7(aid: str, patient: str, npi: str, code: str, start: str, end: str, minutes: int) -> str:
    return "\r".join([
        f"MSH|^~\\&|AGENCYEHR|PINECREST|SCHED|PLATFORM|20261213080000||SIU^S12|MSG{aid[-4:]}|P|2.3",
        f"SCH|{aid}||||||{code}^visit|||{minutes}|min|^^{minutes}^{start}^{end}",
        f"PID|1||{patient}||Doe^Pat",
        f"AIP|1||{npi}^Clinician",
    ])


RECORDS: dict[str, Any] = {
    "ana": fhir("A-1001", "P-501", "1234567893", "SN", "2026-12-14T09:00:00-08:00", "2026-12-14T10:00:00-08:00"),
    "ben": fhir("A-1002", "P-502", "2345678900", "PT", "2026-12-14T11:00:00-08:00", "2026-12-14T11:45:00-08:00"),
    "cho": fhir("A-1003", "P-503", "3456789015", "SN", "2026-12-15T09:00:00", "2026-12-15T10:00:00"),
    "dee": fhir("A-1004", None, "1234567893", "OT", "2026-12-15T13:00:00-08:00", "2026-12-15T14:00:00-08:00"),
    "eli": fhir("A-1005", "P-505", "1234567890", "HHA", "2026-12-16T08:00:00-08:00", "2026-12-16T10:00:00-08:00"),
    "fay": fhir("A-1006", "P-506", "4567890122", "HAH", "2026-12-16T15:00:00-08:00", "2026-12-16T16:30:00-08:00"),
    "gia": hl7("A-2001", "P-701", "2345678900", "SN", "20261214093000", "20261214103000", 60),
    "hal": hl7("A-2002", "P-702", "3456789015", "PT", "20261214140000", "20261214144500", 45),
}

CUSTOMERS: dict[str, dict[str, Any]] = {
    "lakeshore": {
        "id": "lakeshore", "name": "Lakeshore Home Health (fictional)", "flow": "fhir",
        "tagline": "Modern EHR with a FHIR R4 API, 30,000 visits a month",
        "systems": ["EHR (FHIR R4)", "field-staff app"], "volume": 30000, "visit_types": ["SN", "PT", "OT", "HHA"],
        "webhook_url": "https://hooks.lakeshore.test/schedule", "workers": ["ana", "ben"],
        "notes": "Our EHR publishes Appointment changes through a subscription. Dispatch must see a cancelled visit "
                 "within minutes. Monday morning is our peak: most reschedules arrive then. A cancellation must "
                 "reach dispatch exactly once, or the patient is called twice.",
    },
    "pinecrest": {
        "id": "pinecrest", "name": "Pinecrest Care at Home (fictional)", "flow": "hl7",
        "tagline": "Older EHR behind an interface engine, HL7 v2 SIU messages, 9,000 visits a month",
        "systems": ["EHR (HL7 v2)", "interface engine"], "volume": 9000, "visit_types": ["SN", "PT"],
        "webhook_url": "https://engine.pinecrest.test/hooks/schedule", "workers": ["gia", "hal"],
        "notes": "Scheduling changes leave the EHR as HL7 v2 SIU messages through our interface engine. Times in "
                 "the messages carry no time zone. The vendor documentation for the timing field is two pages and "
                 "partly wrong. Our schedulers see the final status of a visit in the dispatcher screen.",
    },
    "harborview": {
        "id": "harborview", "name": "Harborview Hospital at Home (fictional)", "flow": "hospital",
        "tagline": "Hospital program with its own visit codes, 4,500 visits a month",
        "systems": ["hospital EHR", "billing"], "volume": 4500, "visit_types": ["SN"],
        "webhook_url": "https://integrations.harborview.test/schedule", "workers": ["fay", "ana"],
        "notes": "Our hospital-at-home visits use custom visit codes that do not match the standard home health "
                 "ones. Billing must see each cancellation once. Patient data handling is non-negotiable for our "
                 "compliance office.",
    },
}
