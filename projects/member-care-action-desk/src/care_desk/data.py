"""Synthetic tenants, plan policies and member FHIR bundles. Everything here is invented."""
from __future__ import annotations

from datetime import date, timedelta

AS_OF = date(2026, 12, 1)

TENANTS = {
    "northwind": {
        "name": "Northwind Health Plan (fictional)",
        "pdc_threshold": 0.80,
        "channels": ["sms", "phone"],
        "send_window": (9, 18),
        "tools": ["send_message", "request_refill", "schedule_visit", "pharmacist_referral"],
        "auto_approve": [],
    },
    "bluepeak": {
        "name": "BluePeak Mutual (fictional)",
        "pdc_threshold": 0.90,
        "channels": ["email", "phone"],
        "send_window": (10, 16),
        "tools": ["send_message", "schedule_visit", "pharmacist_referral"],
        "auto_approve": ["send_message"],
    },
}

POLICIES = {
    "northwind": [
        ("NW-RX-1", "Medication adherence: when proportion of days covered for a statin or diabetes medicine is below 80 percent, offer a refill request and a 90-day supply."),
        ("NW-RX-2", "Pharmacist referral: members on five or more active medicines may be offered a free medication review with a plan pharmacist."),
        ("NW-Q-1", "Diabetes quality: members with diabetes should have an A1c test at least once every twelve months. Offer to schedule a lab visit."),
        ("NW-Q-2", "Breast cancer screening: offer to schedule a mammogram when none is recorded in the last 27 months for eligible members."),
        ("NW-CM-1", "Care access: after an emergency department visit, schedule a primary care follow-up within 7 days."),
        ("NW-COM-1", "Outreach messages are plain language, never name a diagnosis or a medicine, and say how to opt out."),
    ],
    "bluepeak": [
        ("BP-RX-1", "Adherence outreach: BluePeak contacts members when proportion of days covered falls below 90 percent. Refills are placed by the member, not by the plan."),
        ("BP-Q-1", "A1c testing: members with diabetes need an A1c test every twelve months; invite them to book a lab visit."),
        ("BP-Q-2", "Mammogram reminders go to eligible members with no screening in 27 months, offering to book one."),
        ("BP-CM-1", "Emergency department follow-up: book a primary care visit within 7 days of discharge."),
        ("BP-COM-1", "Messages must not mention conditions or drug names. Each message includes opt-out wording."),
    ],
}


def _d(days_ago: int) -> str:
    return (AS_OF - timedelta(days=days_ago)).isoformat()


def _patient(pid: str, name: str, birth: str, gender: str, consent: list[str], lang: str = "en") -> dict:
    return {"resourceType": "Patient", "id": pid, "name": [{"given": [name.split()[0]], "family": name.split()[1]}], "birthDate": birth, "gender": gender,
            "communication": [{"language": {"coding": [{"code": lang}]}}],
            "extension": [{"url": "urn:demo:consented-channels", "valueString": ",".join(consent)}]}


def _condition(pid: str, code: str) -> dict:
    return {"resourceType": "Condition", "id": f"c-{pid}-{code}", "subject": {"reference": f"Patient/{pid}"}, "code": {"coding": [{"system": "http://hl7.org/fhir/sid/icd-10-cm", "code": code}]}}


def _fill(pid: str, drug: str, days_ago: int, supply: int) -> dict:
    return {"resourceType": "MedicationDispense", "id": f"md-{pid}-{drug}-{days_ago}", "status": "completed", "subject": {"reference": f"Patient/{pid}"},
            "medicationCodeableConcept": {"text": drug}, "whenHandedOver": _d(days_ago), "daysSupply": {"value": supply}}


def _encounter(pid: str, cls: str, days_ago: int) -> dict:
    return {"resourceType": "Encounter", "id": f"e-{pid}-{cls}-{days_ago}", "status": "finished", "class": {"code": cls}, "subject": {"reference": f"Patient/{pid}"}, "period": {"start": _d(days_ago)}}


def _obs(pid: str, loinc: str, days_ago: int) -> dict:
    return {"resourceType": "Observation", "id": f"o-{pid}-{loinc}-{days_ago}", "status": "final", "subject": {"reference": f"Patient/{pid}"},
            "code": {"coding": [{"system": "http://loinc.org", "code": loinc}]}, "effectiveDateTime": _d(days_ago)}


def _bundle(*res: dict) -> dict:
    return {"resourceType": "Bundle", "type": "collection", "entry": [{"resource": r} for r in res]}


def _members() -> dict:
    m = {}

    def add(mid: str, tenant: str, label: str, *res: dict) -> None:
        m[mid] = {"id": mid, "tenant": tenant, "label": label, "bundle": _bundle(*res)}

    add("nw-001", "northwind", "Missed refills, overdue A1c",
        _patient("nw-001", "Rosa Delgado", "1962-04-11", "female", ["sms", "phone"]), _condition("nw-001", "E11.9"),
        _fill("nw-001", "metformin", 170, 30), _fill("nw-001", "metformin", 120, 30), _fill("nw-001", "metformin", 60, 30),
        _obs("nw-001", "4548-4", 500), _obs("nw-001", "24606-6", 200))
    add("nw-002", "northwind", "ED visit with no follow-up",
        _patient("nw-002", "Marcus Hale", "1979-09-02", "male", ["phone"]), _encounter("nw-002", "EMER", 4))
    add("nw-003", "northwind", "No consent on file",
        _patient("nw-003", "Ingrid Sato", "1968-01-23", "female", []), _fill("nw-003", "atorvastatin", 150, 30))
    add("nw-004", "northwind", "Bad data (invalid bundle)",
        {"resourceType": "Patient", "id": "nw-004", "birthDate": "1970-13-40", "gender": "female"},
        {"resourceType": "MedicationDispense", "id": "md-x", "status": "completed", "subject": {"reference": "Patient/nobody"}, "daysSupply": {"value": -5}})
    add("bp-001", "bluepeak", "Adherence below this plan's bar",
        _patient("bp-001", "Devon Okafor", "1958-07-30", "male", ["email"]),
        _fill("bp-001", "lisinopril", 180, 30), _fill("bp-001", "lisinopril", 150, 30), _fill("bp-001", "lisinopril", 120, 30),
        _fill("bp-001", "lisinopril", 90, 30), _fill("bp-001", "lisinopril", 40, 30), _fill("bp-001", "lisinopril", 10, 30))
    add("bp-002", "bluepeak", "Screening overdue",
        _patient("bp-002", "Lena Vogt", "1971-03-15", "female", ["email", "phone"]), _obs("bp-002", "24606-6", 900))
    return m


MEMBERS = _members()
