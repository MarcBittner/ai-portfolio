"""Detections as code. Each rule carries the events that must fire it and the ones that must not."""

from collections.abc import Callable
from dataclasses import dataclass, field

from .world import BAD_IP, OFFICE_IP, OUTSIDE, PROD


@dataclass(frozen=True)
class Detection:
    id: str
    title: str
    severity: int
    technique: str
    surface: str
    rule: Callable[[dict], bool]
    fires_on: list = field(default_factory=list)
    quiet_on: list = field(default_factory=list)
    misses: str = ""


def _ev(source, action, **detail):
    return {"source": source, "action": action, "detail": detail}


DETECTIONS = [
    Detection(
        "unsigned-process-reads-browser-secrets", "Unsigned program read the browser cookie store", 3, "T1539 Steal Web Session Cookie", "endpoint",
        lambda e: e["source"] == "edr" and not e["detail"].get("signed", True) and "cookie" in e["detail"].get("reads", ""),
        [_ev("edr", "ProcessStart", signed=False, reads="browser cookie store")],
        [_ev("edr", "ProcessStart", signed=True, reads="browser cookie store"), _ev("edr", "ProcessStart", signed=False, reads="project files")],
        "A signed program abused to do the same thing.",
    ),
    Detection(
        "sso-session-from-new-network", "Staff sign-on used from a network that person never uses", 3, "T1550 Use Alternate Authentication Material", "cloud",
        lambda e: e["action"] == "AssumeRoleWithSAML" and e["detail"].get("ip") != e["detail"].get("usual_ip"),
        [_ev("cloudtrail", "AssumeRoleWithSAML", ip=BAD_IP, usual_ip=OFFICE_IP, mfa=True)],
        [_ev("cloudtrail", "AssumeRoleWithSAML", ip=OFFICE_IP, usual_ip=OFFICE_IP, mfa=True)],
        "An attacker proxying through the person's own laptop.",
    ),
    Detection(
        "access-key-made-for-someone-else", "Long-lived access key created for a different identity", 3, "T1098.001 Additional Cloud Credentials", "cloud",
        lambda e: e["action"] == "CreateAccessKey" and e["detail"].get("for_user") != e.get("actor"),
        [{**_ev("cloudtrail", "CreateAccessKey", for_user="svc-reporting"), "actor": "sam.ortiz"}],
        [{**_ev("cloudtrail", "CreateAccessKey", for_user="ana.ruiz"), "actor": "ana.ruiz"}],
        "A key an attacker creates for the identity they already hold.",
    ),
    Detection(
        "audit-trail-stopped", "Audit logging was switched off", 5, "T1562.008 Disable Cloud Logs", "cloud",
        lambda e: e["action"] in ("StopLogging", "DeleteTrail"),
        [_ev("cloudtrail", "StopLogging"), _ev("cloudtrail", "DeleteTrail")],
        [_ev("cloudtrail", "StartLogging"), _ev("cloudtrail", "DescribeTrails")],
        "Quietly narrowing what the trail records instead of stopping it.",
    ),
    Detection(
        "patient-data-shared-outside-org", "Patient database snapshot shared with an outside account", 5, "T1537 Transfer Data to Cloud Account", "cloud",
        lambda e: e["action"] == "ModifyDBSnapshotAttribute" and bool(e["detail"].get("holds_patient_data")) and e["detail"].get("shared_with") != PROD,
        [_ev("cloudtrail", "ModifyDBSnapshotAttribute", holds_patient_data=True, shared_with=OUTSIDE)],
        [_ev("cloudtrail", "ModifyDBSnapshotAttribute", holds_patient_data=True, shared_with=PROD), _ev("cloudtrail", "ModifyDBSnapshotAttribute", holds_patient_data=False, shared_with=OUTSIDE)],
        "Data copied out row by row through the application.",
    ),
]


def run_tests() -> list[dict]:
    out = []
    for d in DETECTIONS:
        cases = [d.rule(e) for e in d.fires_on] + [not d.rule(e) for e in d.quiet_on]
        out.append({"id": d.id, "passed": sum(cases), "total": len(cases)})
    return out
