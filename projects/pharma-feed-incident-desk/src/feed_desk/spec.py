"""Feed contracts, severity and SLA tables. All routing decisions are data here, not model output."""
from __future__ import annotations

AS_OF = "2026-12-01"

FEEDS = {
    "pharmacy_dispense": {
        "label": "Specialty pharmacy dispense file",
        "columns": ["rx_id", "patient_id", "ndc", "dispense_date", "quantity", "status", "notes"],
        "key": ["rx_id"], "ndc": "ndc", "dates": ["dispense_date"], "free_text": "notes",
        "status_col": "status", "status_ok": {"DISPENSED", "SHIPPED", "CANCELLED", "ON_HOLD"},
        "baseline_rows": 40,
    },
    "hub_referral": {
        "label": "Hub referral file",
        "columns": ["referral_id", "patient_id", "referral_date", "payer_id", "status", "notes"],
        "key": ["referral_id"], "ndc": None, "dates": ["referral_date"], "free_text": "notes",
        "status_col": "status", "status_ok": {"NEW", "BV_PENDING", "PA_PENDING", "APPROVED", "DENIED"},
        "baseline_rows": 60,
    },
    "payer_claims": {
        "label": "Payer claims file",
        "columns": ["claim_id", "patient_id", "ndc", "service_date", "paid_amount", "status", "notes"],
        "key": ["claim_id"], "ndc": "ndc", "dates": ["service_date"], "free_text": "notes",
        "status_col": "status", "status_ok": {"PAID", "REJECTED", "REVERSED"},
        "baseline_rows": 50,
    },
}

PRIORITY_SLA = {"P1": (15, 240), "P2": (60, 480), "P3": (240, 2880), "P4": (480, 7200)}
TIER_FACTOR = {"premier": 0.5, "standard": 1.0}

CAUSE_OWNER = {
    "phi_in_free_text": "Privacy and Security",
    "empty_file": "Data Engineering",
    "schema_drift": "Data Engineering",
    "volume_drop": "Support Engineering",
    "duplicate_replay": "Support Engineering",
    "code_quality": "Support Engineering",
    "clean": "Support Engineering",
}

PERMANENT_FIX = {
    "schema_drift": "Header contract test at the landing zone that rejects the file before ingestion, plus a change-notice clause with the sending pharmacy.",
    "volume_drop": "Expected-volume monitor per sender that alerts before the customer notices, with a late-file runbook.",
    "phi_in_free_text": "Mask free-text fields at the edge and ask senders to drop the notes column.",
    "duplicate_replay": "Idempotent load keyed on the file checksum so a re-sent file is skipped.",
    "code_quality": "Reference-data check (NDC directory, date window) at validation with a per-sender defect report.",
    "empty_file": "Zero-byte guard and sender heartbeat check.",
    "clean": "",
}
