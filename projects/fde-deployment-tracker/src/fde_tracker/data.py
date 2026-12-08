"""Three synthetic customer engagements. Everything here is fictional."""
from __future__ import annotations

from typing import Any

AS_OF = "2026-12-01"


def _log(start_hour: int, codes: list[tuple[int, str]]) -> list[str]:
    day = 19
    out = []
    for i, (code, msg) in enumerate(codes):
        h = start_hour + i * 4
        out.append(f"2026-11-{day + h // 24:02d}T{h % 24:02d}:02:11Z POST /hooks/intake {code} {msg}")
    return out


_OK = (200, "ok 84ms")
_BAD = (401, "signature mismatch (key id k2, expected k3)")

SAMPLE_TEXT = ["Cannot reset my password", "Invoice total looks wrong", "App crashes on login",
               "Need a refund for order", "Where is my parcel", "Update my delivery address"]


def _samples(shape: str) -> list[dict[str, Any]]:
    out = []
    for i, text in enumerate(SAMPLE_TEXT):
        ts = f"2026-11-0{i + 1}T09:1{i}:00Z"
        who = f"user{i}@mail.example"
        if shape == "flat":
            out.append({"id": f"T-{1001 + i}", "body": text, "created_at": ts,
                        "requester_email": who, "priority": ["low", "high"][i % 2]})
        elif shape == "nested":
            out.append({"ticket": {"number": f"B-{2201 + i}", "description": text, "createdAt": ts},
                        "requester": {"email": who}, "urgency": f"p{i % 3 + 1}"})
        else:
            out.append({"number": f"C-{3301 + i}", "message": text, "opened_at": ts,
                        "contact": {"email": who}, "urgency": ["normal", "urgent"][i % 2]})
    return out


CUSTOMERS: dict[str, dict[str, Any]] = {
    "alder": {
        "id": "alder", "name": "Alder Logistics", "tagline": "support-ticket scoring, clean rollout",
        "notes": [
            {"id": "N1", "date": "2026-11-03", "side": "customer", "who": "Ops director",
             "text": "We need every support ticket scored within five minutes. "
                     "Our agents sign in through Okta, so SSO is a must."},
            {"id": "N2", "date": "2026-11-06", "side": "customer", "who": "IT lead",
             "text": "Our firewall only lets known egress IPs in. "
                     "Please send us your static IPs by 2026-11-20."},
            {"id": "N3", "date": "2026-11-10", "side": "fde", "who": "FDE",
             "text": "We'll set the rate limit to 120 requests/min and confirm by 2026-11-17."},
            {"id": "N4", "date": "2026-11-24", "side": "fde", "who": "FDE",
             "text": "We will run the on-call handover and write the runbook by 2026-12-15."},
        ],
        "baseline": ["sso", "ip_allowlist", "rate_limit", "training"],
        "done": ["N2:ip_allowlist", "N3:rate_limit"],
        "deployed": {"region": "us-east-1", "auth": "sso_saml", "mask": []},
        "samples": _samples("flat"),
        "deliveries": _log(0, [_OK] * 20),
        "logs": {"webhook": _log(0, [_OK] * 20)},
    },
    "brightwave": {
        "id": "brightwave", "name": "Brightwave Health", "tagline": "EU patient messages, strict data rules",
        "notes": [
            {"id": "B1", "date": "2026-11-04", "side": "customer", "who": "Clinical ops lead",
             "text": "Patient messages contain PII, so everything must stay in the EU. "
                     "Our nurses sign in with Entra, so SSO is required."},
            {"id": "B2", "date": "2026-11-09", "side": "customer", "who": "Security officer",
             "text": "We are waiting on legal to sign the DPA before any patient data flows."},
            {"id": "B3", "date": "2026-11-12", "side": "fde", "who": "FDE",
             "text": "We'll mask email addresses before storage and confirm the EU region by 2026-11-25."},
            {"id": "B4", "date": "2026-11-26", "side": "customer", "who": "IT lead",
             "text": "The security review needs the SOC 2 report first."},
            {"id": "B5", "date": "2026-11-30", "side": "customer", "who": "Clinical ops lead",
             "text": "Also, the SLA must be 99.9% uptime."},
        ],
        "baseline": ["pii", "data_residency", "sso", "security_review"],
        "done": [],
        "deployed": {"region": "us-east-1", "auth": "sso_saml", "mask": []},
        "samples": _samples("nested"),
        "deliveries": _log(0, [_OK] * 20),
        "logs": {"webhook": _log(0, [_OK] * 20)},
    },
    "cinder": {
        "id": "cinder", "name": "Cinder Retail", "tagline": "deliveries failing since a key rotation",
        "notes": [
            {"id": "C1", "date": "2026-11-05", "side": "customer", "who": "Head of support",
             "text": "Card numbers sometimes appear in tickets, so PII has to be masked."},
            {"id": "C2", "date": "2026-11-08", "side": "customer", "who": "IT lead",
             "text": "We have a hard rate limit of 60 requests/min on our side."},
            {"id": "C3", "date": "2026-11-12", "side": "fde", "who": "FDE",
             "text": "We'll agree the egress IP allowlist by 2026-11-18."},
            {"id": "C4", "date": "2026-11-20", "side": "customer", "who": "Platform engineer",
             "text": "Heads up, we rotated the signing secret on 2026-11-20 after a leaked key scare."},
            {"id": "C5", "date": "2026-11-27", "side": "customer", "who": "Head of support",
             "text": "Many of our tickets are not getting scored since last week."},
        ],
        "baseline": ["pii", "rate_limit", "ip_allowlist"],
        "done": ["C3:ip_allowlist"],
        "deployed": {"region": "us-east-1", "auth": "api_key", "mask": ["contact.email"]},
        "samples": _samples("cinder"),
        "deliveries": _log(0, [_OK] * 12 + [_BAD] * 8),
        "logs": {"webhook": _log(0, [_OK] * 12 + [_BAD] * 8)},
    },
}


def get_customer(cid: str) -> dict[str, Any]:
    return CUSTOMERS[cid]


def customer_summary(c: dict[str, Any]) -> dict[str, Any]:
    return {"id": c["id"], "name": c["name"], "tagline": c["tagline"], "notes": len(c["notes"])}
