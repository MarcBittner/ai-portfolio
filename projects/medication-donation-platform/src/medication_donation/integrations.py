"""Partner integrations: health system, pharmacy and logistics messages screened for PHI handling."""

from . import audit, phi
from .models import PartnerMessage

REQUIRED = {
    "health_system": ("messageType", "donationReference", "lines"),
    "pharmacy": ("messageType", "orderReference", "pharmacyId", "skuId", "quantity"),
    "logistics": ("messageType", "shipmentReference", "trackingId", "temperatureC", "lines"),
}
LINE_REQUIRED = {
    "health_system": ("skuId", "lot", "expiresOn", "quantity"),
    "pharmacy": (),
    "logistics": ("skuId", "quantity"),
}
REFERENCE_FIELD = {
    "health_system": "donationReference",
    "pharmacy": "orderReference",
    "logistics": "shipmentReference",
}

SAMPLE_MESSAGES = [
    {
        "partner": "health_system",
        "payload": {
            "_meta": {"transport": "tls1.3"},
            "messageType": "donation.intake.v1",
            "donationReference": "DON-2031",
            "healthSystem": "Lakeshore Regional Medical Center",
            "warehouse": "Central Pharmacy Dock 2",
            "preparedBy": {
                "contactName": "Dana Whitfield",
                "email": "dana.whitfield@lakeshore.example",
                "phone": "555-0188",
            },
            "patient": {
                "patientName": "Maria Lopez",
                "dob": "1971-03-14",
                "mrn": "MRN-88421",
                "address": {
                    "street": "12 Oak St",
                    "city": "Houston",
                    "state": "TX",
                    "postalCode": "77002",
                },
            },
            "lines": [
                {"skuId": "SKU-0001", "lot": "L-2031-A", "expiresOn": "2027-06-30", "quantity": 24},
            ],
        },
    },
    {
        "partner": "pharmacy",
        "payload": {
            "_meta": {"transport": "tls1.3"},
            "messageType": "fulfillment.order.v1",
            "orderReference": "RX-55021",
            "pharmacyId": "PH-118",
            "destinationPharmacy": "Memorial Community Pharmacy",
            "patientName": "Maria Lopez",
            "dob": "1971-03-14",
            "memberId": "HP-99310",
            "skuId": "SKU-0001",
            "lot": "L-2031-A",
            "quantity": 24,
            "shipBy": "2026-12-24",
        },
    },
    {
        "partner": "logistics",
        "payload": {
            "_meta": {"transport": "tls1.2"},
            "messageType": "shipment.temperature_log.v1",
            "shipmentReference": "SHP-77410",
            "trackingId": "TRK-1Z9A21",
            "carrier": "Northstar Cold Logistics",
            "recipient": {
                "contactName": "Maria Lopez",
                "phone": "555-0142",
                "address": {"street": "12 Oak St", "city": "Houston", "postalCode": "77002"},
            },
            "lines": [{"skuId": "SKU-0001", "lot": "L-2031-A", "quantity": 24}],
        },
    },
]


def reference_of(partner: str, payload: dict) -> str:
    field = REFERENCE_FIELD.get(partner, "reference")
    return str(payload.get(field) or payload.get("reference") or "")


def missing_fields(partner: str, payload: dict) -> list[str]:
    missing = [key for key in REQUIRED.get(partner, ()) if payload.get(key) in (None, "", [])]
    lines = payload.get("lines")
    if isinstance(lines, list):
        for i, line in enumerate(lines):
            if not isinstance(line, dict):
                missing.append(f"lines[{i}]")
                continue
            for key in LINE_REQUIRED.get(partner, ()):
                if line.get(key) in (None, ""):
                    missing.append(f"lines[{i}].{key}")
    return missing


def _checks(payload: dict, masked: dict, masked_fields: list[dict], missing: list[str]) -> list[dict]:
    transport = (payload.get("_meta") or {}).get("transport", "")
    removed = phi.raw_phi_removed(payload, masked)
    encrypted = transport in ("tls1.2", "tls1.3")
    return [
        {
            "code": "phi_masked",
            "passed": removed,
            "detail": (
                f"{len(masked_fields)} PHI fields masked; no raw identifiers retained."
                if removed
                else "A raw identifier survived masking."
            ),
        },
        {
            "code": "minimum_necessary",
            "passed": not missing,
            "detail": (
                "All required operational fields present."
                if not missing
                else "Missing required field(s): " + ", ".join(missing)
            ),
        },
        {
            "code": "encryption",
            "passed": encrypted,
            "detail": f"Transport encryption: {transport or 'unspecified'}.",
        },
    ]


def serialize(message: PartnerMessage) -> dict:
    return {
        "id": message.id,
        "partner": message.partner,
        "direction": message.direction,
        "message_type": message.message_type,
        "reference": message.reference,
        "masked_payload": message.masked_payload,
        "masked_fields": message.masked_fields,
        "raw_identifier_count": message.raw_identifier_count,
        "checks": message.checks,
        "status": message.status,
        "rejection_reason": message.rejection_reason,
        "processed_at": message.processed_at.isoformat(),
    }


def process_message(partner: str, payload: dict) -> tuple[PartnerMessage, bool]:
    reference = reference_of(partner, payload)
    existing = PartnerMessage.objects.filter(partner=partner, reference=reference).first()
    if existing:
        return existing, False
    masked, masked_fields = phi.mask(payload)
    missing = missing_fields(partner, payload)
    checks = _checks(payload, masked, masked_fields, missing)
    transport = (payload.get("_meta") or {}).get("transport", "")
    if not checks[0]["passed"]:
        reason = "raw identifier survived masking"
    elif missing:
        reason = "missing required field: " + ", ".join(missing)
    elif transport not in ("tls1.2", "tls1.3"):
        reason = "transport encryption required"
    else:
        reason = ""
    message = PartnerMessage.objects.create(
        partner=partner,
        message_type=str(payload.get("messageType", "")),
        reference=reference,
        masked_payload=masked,
        masked_fields=masked_fields,
        raw_identifier_count=len(masked_fields),
        checks=checks,
        status="rejected" if reason else "accepted",
        rejection_reason=reason[:160],
    )
    audit.record(
        "partner.message_processed",
        {
            "partner": partner,
            "reference": reference,
            "status": message.status,
            "masked_fields": len(masked_fields),
        },
    )
    checks = [*checks, {"code": "audit_logged", "passed": True, "detail": f"Audit event recorded for {reference}."}]
    message.checks = checks
    message.save(update_fields=["checks"])
    return message, True


def sync() -> dict:
    created = 0
    messages = []
    for sample in SAMPLE_MESSAGES:
        message, was_created = process_message(sample["partner"], sample["payload"])
        created += int(was_created)
        messages.append(serialize(message))
    return {"processed": len(messages), "created": created, "messages": messages}


def list_messages() -> list[dict]:
    return [serialize(m) for m in PartnerMessage.objects.order_by("id")]
