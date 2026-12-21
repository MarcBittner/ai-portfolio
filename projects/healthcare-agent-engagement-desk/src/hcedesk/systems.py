from __future__ import annotations

TODAY = "2026-12-14"
CLIENT = "Halcyon Health"

EHR = {
    "P-1001": {
        "name": "A. Rivera",
        "dx": ["M05.79"],
        "order": {"drug": "adalimumab", "prescriber": "Dr. Osei", "signed": True, "dx_on_order": "M05.79"},
    },
    "P-1002": {
        "name": "J. Whitfield",
        "dx": ["C50.911"],
        "order": {"drug": "abemaciclib", "prescriber": "Dr. Lund", "signed": True, "dx_on_order": None},
    },
    "P-1003": {
        "name": "M. Okafor",
        "dx": ["K50.90"],
        "order": {"drug": "ustekinumab", "prescriber": "Dr. Osei", "signed": True, "dx_on_order": "K50.90"},
    },
    "P-1004": {
        "name": "S. Nakamura",
        "dx": ["G35"],
        "order": {"drug": "ocrelizumab", "prescriber": "Dr. Patel", "signed": True, "dx_on_order": "G35"},
    },
    "P-1005": {
        "name": "L. Haddad",
        "dx": ["E84.0"],
        "order": {"drug": "elexacaftor", "prescriber": "Dr. Lund", "signed": True, "dx_on_order": "E84.0"},
    },
    "P-1006": {
        "name": "T. Brennan",
        "dx": ["L40.50"],
        "order": {"drug": "secukinumab", "prescriber": "Dr. Patel", "signed": False, "dx_on_order": "L40.50"},
    },
}

CLAIMS = {
    "P-1001": {"eligible": True, "auth": {"status": "expired", "ended": "2026-11-30"}, "last_claim": "paid"},
    "P-1002": {
        "eligible": True,
        "auth": {"status": "active", "ended": "2027-05-31"},
        "last_claim": "denied: diagnosis code missing on order",
    },
    "P-1003": {"eligible": True, "auth": {"status": "active", "ended": "2027-03-31"}, "last_claim": "paid"},
    "P-1004": {
        "eligible": False,
        "auth": {"status": "active", "ended": "2027-02-28"},
        "last_claim": "denied: member not eligible",
    },
    "P-1005": {"eligible": True, "auth": {"status": "active", "ended": "2027-06-30"}, "last_claim": "paid"},
    "P-1006": {"eligible": True, "auth": {"status": "pending", "ended": None}, "last_claim": "none"},
}

PHARMACY = {
    "P-1001": {"fill": "on hold", "reason": "authorization", "ship_due": "2026-12-09"},
    "P-1002": {"fill": "on hold", "reason": "claim rejected", "ship_due": "2026-12-10"},
    "P-1003": {"fill": "delivery failed", "reason": "address mismatch", "ship_due": "2026-12-11"},
    "P-1004": {"fill": "on hold", "reason": "eligibility", "ship_due": "2026-12-08"},
    "P-1005": {"fill": "shipped", "reason": None, "ship_due": "2026-12-13"},
    "P-1006": {"fill": "not started", "reason": "order unsigned", "ship_due": "2026-12-15"},
}

CRM = {
    "P-1001": {"phone": "555-0101", "address": "14 Alder St", "notes": []},
    "P-1002": {"phone": "555-0102", "address": "9 Birch Ave", "notes": []},
    "P-1003": {"phone": "555-0103", "address": "221 Cedar Ln Apt 4", "notes": []},
    "P-1004": {"phone": "555-0104", "address": "77 Dune Rd", "notes": []},
    "P-1005": {"phone": "555-0105", "address": "5 Elm Ct", "notes": []},
    "P-1006": {"phone": "555-0106", "address": "310 Fir Way", "notes": []},
}
PHARMACY_ADDRESS = {"P-1003": "221 Cedar Lane"}

ADDRESSES = sorted(
    {c["address"] for c in CRM.values()} | set(PHARMACY_ADDRESS.values()),
    key=len,
    reverse=True,
)

SYSTEMS = {
    "ehr": {
        "label": "EHR / EMR (FHIR R4 facade)",
        "interface": "FHIR R4 — MedicationRequest, Condition",
        "access": "read-only by default; order amendment and signature request need a named approver",
        "owner": "clinical informatics",
        "tools": ["get_order"],
        "phi": "patient id, name, diagnosis, order",
    },
    "claims": {
        "label": "Claims and prior authorization",
        "interface": "X12 278 / 837 — eligibility, authorization, claim status",
        "access": "read-only by default; renewal and eligibility request need a named approver",
        "owner": "revenue cycle",
        "tools": ["get_coverage"],
        "phi": "patient id, member id, eligibility, claim history",
    },
    "pharmacy": {
        "label": "Specialty pharmacy",
        "interface": "NCPDP SCRIPT — fill status, ship date, delivery address",
        "access": "read, release hold on approval",
        "owner": "specialty pharmacy operations",
        "tools": ["get_fill"],
        "phi": "patient id, delivery address, fill status",
    },
    "crm": {
        "label": "Patient CRM",
        "interface": "REST — contact, address, notes",
        "access": "read, add note on approval",
        "owner": "patient access",
        "tools": ["get_contact"],
        "phi": "patient id, phone, address, notes",
    },
}
