"""Invented team and work. People and leaders are roles on purpose."""

from .models import Setup

PAY, BOOK, PLAT, PART, PROD = ("VP Payments Engineering", "Director, Booking Engineering",
                               "Director, Platform Engineering", "Head of Partner Integrations",
                               "Director, Traveler Apps")

SAMPLE = {
    "start": "2027-01-11",
    "weeks": 4,
    "holidays": ["2027-01-18"],
    "people": [
        {"name": "Senior AppSec engineer", "skills": ["appsec", "payments", "ai"], "days_per_week": 4},
        {"name": "AppSec engineer", "skills": ["appsec", "ai"], "days_per_week": 4,
         "off": ["2027-01-25", "2027-01-26", "2027-01-27"]},
        {"name": "Senior cloud security engineer", "skills": ["cloud", "infra", "payments"], "days_per_week": 3},
        {"name": "Cloud security engineer", "skills": ["cloud"], "days_per_week": 4},
        {"name": "Infrastructure security engineer", "skills": ["infra", "cloud"], "days_per_week": 4},
    ],
    "policy": {"vendor_start": "2027-01-19", "vendor_days": 5},
    "items": [
        {"id": "R1", "kind": "review", "title": "Card storage moves to a new payment provider", "owner": PAY,
         "needs": ["appsec", "payments"], "days": 5, "data": "card", "arrived": "2027-01-07",
         "launch": "2027-01-29", "buffer_days": 4},
        {"id": "R2", "kind": "review", "title": "Airline partner API for order changes", "owner": PART,
         "needs": ["appsec"], "days": 4, "data": "identity", "arrived": "2027-01-08", "launch": "2027-01-29",
         "buffer_days": 3, "launch_fixed": True},
        {"id": "R3", "kind": "review", "title": "AI assistant that can rebook a trip", "owner": PROD,
         "needs": ["appsec", "ai"], "days": 5, "data": "customer", "arrived": "2027-01-06", "launch": "2027-01-28",
         "buffer_days": 3, "ai_acts": True},
        {"id": "R4", "kind": "review", "title": "Expense export to customer finance tools", "owner": BOOK,
         "needs": ["appsec"], "days": 3, "data": "customer", "arrived": "2027-01-11", "launch": "2027-02-02",
         "buffer_days": 3},
        {"id": "R5", "kind": "review", "title": "Second region goes live for European customers", "owner": PLAT,
         "needs": ["cloud"], "days": 5, "data": "customer", "arrived": "2027-01-08", "launch": "2027-02-05",
         "buffer_days": 5},
        {"id": "F1", "kind": "finding", "title": "Booking lookup returns another traveler's passport details",
         "owner": BOOK, "needs": ["appsec"], "days": 2, "data": "identity", "arrived": "2027-01-07",
         "severity": "high", "exposure": "internet", "eng_days": 4},
        {"id": "F2", "kind": "finding", "title": "Card form loads a script with no integrity check", "owner": PAY,
         "needs": ["appsec", "payments"], "days": 2, "data": "card", "arrived": "2026-12-28", "severity": "medium",
         "exposure": "internet", "eng_days": 3},
        {"id": "F3", "kind": "finding", "title": "Staging account can read backups with passport scans",
         "owner": PLAT, "needs": ["cloud"], "days": 2, "data": "identity", "arrived": "2026-12-29",
         "severity": "high", "exposure": "internal", "eng_days": 3},
        {"id": "F4", "kind": "finding", "title": "Critical library hole on an internal build server", "owner": PLAT,
         "needs": ["infra"], "days": 2, "data": "none", "arrived": "2026-11-05", "severity": "critical",
         "exposure": "internal", "eng_days": 2},
        {"id": "F5", "kind": "finding", "title": "Itinerary bucket role is wider than it needs to be", "owner": PLAT,
         "needs": ["cloud"], "days": 1.5, "data": "customer", "arrived": "2026-11-02", "severity": "medium",
         "exposure": "internal", "eng_days": 2},
        {"id": "P1", "kind": "project", "title": "Secret scanning in every build pipeline", "owner": PLAT,
         "needs": ["appsec"], "days": 6, "arrived": "2027-01-04"},
        {"id": "P2", "kind": "project", "title": "Penetration test retest for the card environment", "owner": PAY,
         "needs": ["appsec", "payments"], "days": 3, "data": "card", "arrived": "2027-01-04", "due": "2027-01-29",
         "audit": "PCI DSS 11.4 retest evidence"},
        {"id": "P3", "kind": "project", "title": "Threat model training for product teams", "owner": BOOK,
         "needs": ["appsec"], "days": 3, "arrived": "2027-01-04"},
        {"id": "P4", "kind": "project", "title": "Cloud baseline check on every change", "owner": PLAT,
         "needs": ["cloud"], "days": 8, "arrived": "2027-01-04"},
        {"id": "P6", "kind": "project", "title": "Smaller roles for the deploy pipelines", "owner": PLAT,
         "needs": ["infra"], "days": 9, "arrived": "2027-01-04"},
        {"id": "P5", "kind": "project", "title": "Change management evidence for the auditors", "owner": PLAT,
         "needs": ["infra"], "days": 6, "arrived": "2027-01-05", "due": "2027-01-27",
         "audit": "SOC 2 CC8.1 and ISO 27001 A.8.32 samples"},
    ],
}


def sample() -> Setup:
    return Setup.model_validate(SAMPLE)
