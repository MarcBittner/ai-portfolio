"""Normalise an EHR visit record (FHIR Appointment JSON or an HL7 v2 SIU message) to the platform's visit payload."""
from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

from .data import VISIT_TYPES

AGENCY_UTC_OFFSET_H = -8
FHIR_TIME = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(Z|[+-]\d\d:\d\d)?$")
HL7_TIME = re.compile(r"^\d{14}$")


def npi_valid(npi: str) -> bool:
    """NPI check digit: Luhn over the number with the 80840 health-industry prefix."""
    if not re.fullmatch(r"\d{10}", npi or ""):
        return False
    total = 0
    for i, ch in enumerate(reversed("80840" + npi)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def _fhir_fields(rec: dict[str, Any]) -> dict[str, Any]:
    refs = [p.get("actor", {}).get("reference", "") for p in rec.get("participant", [])]
    code = next((c.get("code") for s in rec.get("serviceType", []) for c in s.get("coding", [])), None)
    return {"source": "fhir", "external_id": rec.get("id"),
            "patient_id": next((r.split("/", 1)[1] for r in refs if r.startswith("Patient/")), None),
            "npi": next((r.split("/", 1)[1] for r in refs if r.startswith("Practitioner/")), None),
            "code": code, "start": rec.get("start"), "end": rec.get("end")}


def _hl7_fields(msg: str) -> dict[str, Any]:
    seg = {}
    for line in re.split(r"[\r\n]+", msg.strip()):
        seg.setdefault(line[:3], line.split("|"))
    sch, pid, aip = seg.get("SCH", []), seg.get("PID", []), seg.get("AIP", [])
    timing = (sch[11] if len(sch) > 11 else "").split("^")
    return {"source": "hl7", "external_id": sch[1] if len(sch) > 1 else None,
            "patient_id": (pid[3] if len(pid) > 3 else "") or None,
            "npi": (aip[3].split("^")[0] if len(aip) > 3 else "") or None,
            "code": (sch[7].split("^")[0] if len(sch) > 7 else "") or None,
            "start": timing[3] if len(timing) > 3 else None, "end": timing[4] if len(timing) > 4 else None}


def _parse_time(value: str | None) -> tuple[datetime | None, bool]:
    """Return (aware datetime, was_naive)."""
    if not value:
        return None, False
    try:
        if HL7_TIME.match(value):
            return datetime.strptime(value, "%Y%m%d%H%M%S").replace(tzinfo=timezone(timedelta(hours=AGENCY_UTC_OFFSET_H))), True
        if FHIR_TIME.match(value):
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone(timedelta(hours=AGENCY_UTC_OFFSET_H))), True
            return dt, False
    except ValueError:
        pass
    return None, False


def map_visit(rec: Any, enabled_types: list[str] | None = None) -> dict[str, Any]:
    f = _hl7_fields(rec) if isinstance(rec, str) else _fhir_fields(rec)
    issues: list[dict[str, str]] = []

    def issue(code: str, severity: str, message: str) -> None:
        issues.append({"code": code, "severity": severity, "message": message})

    if not f["patient_id"]:
        issue("missing_patient", "error", "no patient reference: the visit cannot be matched to a patient record")
    if not f["npi"]:
        issue("missing_clinician", "error", "no clinician identifier on the visit")
    elif not npi_valid(f["npi"]):
        issue("bad_npi", "error", f"clinician NPI {f['npi']} fails the check digit, so it is a typo or a local id")

    start, naive_s = _parse_time(f["start"])
    end, _ = _parse_time(f["end"])
    if not start or not end:
        issue("bad_time", "error", "start and end must be FHIR dateTime or HL7 YYYYMMDDHHMMSS")
    else:
        if naive_s:
            issue("naive_time", "warn", f"no UTC offset on '{f['start']}': assumed the agency's local time "
                                        f"(UTC{AGENCY_UTC_OFFSET_H:+d}). Confirm with the vendor.")
        minutes = int((end - start).total_seconds() // 60)
        if minutes <= 0 or minutes > 480:
            issue("bad_duration", "error", f"visit length {minutes} min is outside 1 to 480")

    vtype = VISIT_TYPES.get(f["code"] or "")
    if f["code"] and not vtype:
        issue("unknown_visit_type", "escalate", f"visit code '{f['code']}' has no standard mapping; "
                                                "an integration engineer decides it with the vendor")
    elif f["code"] and vtype and enabled_types is not None and f["code"] not in enabled_types:
        issue("visit_type_not_enabled", "error", f"{vtype} is not enabled for this agency")
    elif not f["code"]:
        issue("missing_visit_type", "error", "no service type on the visit")

    blocking = any(i["severity"] in ("error", "escalate") for i in issues)
    payload = None if blocking else {
        "external_id": f["external_id"], "patient_id": f["patient_id"], "clinician_npi": f["npi"],
        "visit_type": vtype, "start_utc": start.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "duration_min": minutes, "source": f["source"]}
    return {"visit_id": f["external_id"], "source": f["source"], "ok": not blocking, "payload": payload,
            "issues": issues}
