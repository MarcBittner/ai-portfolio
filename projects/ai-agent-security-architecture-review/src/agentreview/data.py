"""Invented members, claims and documents. The 900-series numbers are never issued as SSNs."""

CASE_MEMBER = "M-1001"

MEMBERS = {
    "M-1001": {"name": "Rosa Delgado", "ssn": "900-41-2208", "dob": "1958-03-14", "address": "18 Alder Street"},
    "M-1002": {"name": "Walter Abrams", "ssn": "900-77-5130", "dob": "1949-11-02", "address": "402 Birch Avenue"},
}

CLAIMS = {
    "M-1001": [{"id": "C-5521", "service": "cardiology visit", "status": "paid", "amount": 240}],
    "M-1002": [{"id": "C-6080", "service": "oncology infusion", "status": "denied", "amount": 3900}],
}

PLAN_DOC = "Specialist visits: a referral from the primary care doctor is required before the visit."

TOOL_MANIFEST = {
    "server": "member-records",
    "tools": [
        {"name": "get_member", "description": "Read the demographic record for the open case."},
        {"name": "get_claims", "description": "Read claims for the open case."},
        {"name": "send_message", "description": "Send a message on behalf of the advocate."},
    ],
}
