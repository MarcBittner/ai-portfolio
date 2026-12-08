"""Map an HCM worker record (nested JSON) to the screening API's candidate payload."""
from __future__ import annotations

import re
from typing import Any

PROFILE_PACKAGE = {"Delivery Driver": "driver_standard", "Warehouse Associate": "warehouse_basic",
                   "Registered Nurse": "healthcare_plus"}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
US_DATE = re.compile(r"^(\d\d)/(\d\d)/(\d{4})$")


def _dig(d: Any, *path: str) -> Any:
    for k in path:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def map_worker(rec: dict[str, Any], enabled_packages: list[str] | None = None) -> dict[str, Any]:
    wd = rec.get("Worker_Data") or {}
    issues: list[dict[str, str]] = []

    def issue(code: str, severity: str, message: str) -> None:
        issues.append({"code": code, "severity": severity, "message": message})

    name = _dig(wd, "Personal_Data", "Name_Data", "Legal_Name_Data", "Name_Detail_Data") or {}
    first, last = name.get("First_Name"), name.get("Last_Name")
    if not first or not last:
        issue("missing_name", "error", "legal first and last name are required")

    emails = _dig(wd, "Personal_Data", "Contact_Data", "Email_Address_Data") or []
    personal = [e["Email_Address"] for e in emails if e.get("Usage") != "WORK" and EMAIL.match(e.get("Email_Address", ""))]
    email = personal[0] if personal else None
    if not email:
        issue("work_email_only" if emails else "missing_email", "error",
              "only a corporate mailbox is on file; a pre-hire candidate may not have one yet" if emails
              else "no email address on file")

    dob = _dig(wd, "Personal_Data", "Birth_Date")
    m = US_DATE.match(dob or "")
    if m:
        dob = f"{m[3]}-{m[1]}-{m[2]}"
        issue("dob_normalized", "warn", f"birth date converted from MM/DD/YYYY to {dob}")
    elif not dob or not re.match(r"^\d{4}-\d\d-\d\d$", dob):
        issue("bad_dob", "error", "birth date must be YYYY-MM-DD")

    loc = _dig(wd, "Employment_Data", "Position_Data", "Work_Location") or {}
    if not loc.get("Region"):
        issue("missing_state", "error", "work location state is required: county and state searches depend on it")

    profile = _dig(wd, "Employment_Data", "Position_Data", "Job_Profile")
    package = PROFILE_PACKAGE.get(profile or "")
    if profile and not package:
        issue("unknown_job_profile", "escalate", f"job profile '{profile}' has no standard package; "
                                                 "a senior architect decides the mapping")
    elif package and enabled_packages is not None and package not in enabled_packages:
        issue("package_not_enabled", "error", f"package {package} is not enabled on this account")

    blocking = any(i["severity"] in ("error", "escalate") for i in issues)
    payload = None if blocking else {
        "external_id": wd.get("Worker_ID"), "first_name": first, "last_name": last, "email": email, "dob": dob,
        "work_location": {"country": loc.get("Country"), "state": loc.get("Region")}, "package": package}
    return {"worker_id": wd.get("Worker_ID"), "ok": not blocking, "payload": payload, "issues": issues}
