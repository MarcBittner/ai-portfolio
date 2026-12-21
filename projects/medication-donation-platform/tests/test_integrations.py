import json

from medication_donation import integrations, phi
from medication_donation.models import AuditEvent, PartnerMessage

RAW_PHI_VALUES = [
    "Maria Lopez",
    "Dana Whitfield",
    "MRN-88421",
    "555-0188",
    "555-0142",
    "12 Oak St",
    "dana.whitfield@lakeshore.example",
    "HP-99310",
    "1971-03-14",
]


def message_by_partner(partner: str) -> PartnerMessage:
    return PartnerMessage.objects.get(partner=partner)


def test_mask_replaces_identifiers_recursively_and_records_paths():
    payload = {
        "messageType": "x",
        "PatientName": "Maria Lopez",
        "nested": {"DOB": "1971-03-14", "Email": "a@b.example"},
        "items": [{"mrn": "MRN-1"}],
        "count": 4,
    }
    masked, fields = phi.mask(payload)
    assert masked["messageType"] == "x"
    assert masked["count"] == 4
    assert masked["PatientName"].startswith("[PHI:identifier:")
    assert masked["nested"]["DOB"].startswith("[PHI:date_of_birth:")
    assert masked["nested"]["Email"].startswith("[PHI:contact:")
    assert masked["items"][0]["mrn"].startswith("[PHI:medical_record:")
    paths = {f["path"] for f in fields}
    assert paths == {"PatientName", "nested.DOB", "nested.Email", "items[0].mrn"}
    assert phi.raw_phi_removed(payload, masked) is True
    assert phi.raw_phi_removed(payload, payload) is False


def test_free_text_patterns_are_scrubbed():
    payload = {"messageType": "x", "notes": "Call 555-0142 or email someone@clinic.example, SSN 123-45-6789"}
    masked, fields = phi.mask(payload)
    text = masked["notes"]
    assert "555-0142" not in text
    assert "someone@clinic.example" not in text
    assert "123-45-6789" not in text
    assert {f["category"] for f in fields} == {"phone", "email", "ssn"}
    assert phi.raw_phi_removed(payload, masked) is True


def test_partner_sync_masks_phi_checks_fields_and_rejects_incomplete_message(client):
    res = client.post("/api/partners/sync").json()
    assert res["processed"] == 3
    assert res["created"] == 3
    assert PartnerMessage.objects.count() == 3
    by_partner = {m["partner"]: m for m in res["messages"]}

    assert by_partner["health_system"]["status"] == "accepted"
    assert by_partner["pharmacy"]["status"] == "accepted"
    logistics = by_partner["logistics"]
    assert logistics["status"] == "rejected"
    assert logistics["rejection_reason"] == "missing required field: temperatureC"

    for message in res["messages"]:
        assert [c["code"] for c in message["checks"]] == [
            "phi_masked",
            "minimum_necessary",
            "encryption",
            "audit_logged",
        ]
        assert all(c["passed"] for c in message["checks"] if c["code"] != "minimum_necessary")
    assert [c["passed"] for c in logistics["checks"] if c["code"] == "minimum_necessary"] == [False]

    health = by_partner["health_system"]
    assert health["raw_identifier_count"] == len(health["masked_fields"])
    assert {f["path"] for f in health["masked_fields"]} >= {
        "preparedBy.contactName",
        "preparedBy.email",
        "preparedBy.phone",
        "patient.patientName",
        "patient.dob",
        "patient.mrn",
        "patient.address",
    }
    assert AuditEvent.objects.filter(kind="partner.message_processed").count() == 3


def test_raw_phi_is_never_stored_or_returned(client):
    client.post("/api/partners/sync")
    for message in integrations.list_messages():
        blob = json.dumps(message)
        for raw in RAW_PHI_VALUES:
            assert raw not in blob
    for message in PartnerMessage.objects.all():
        blob = json.dumps({"payload": message.masked_payload, "fields": message.masked_fields})
        for raw in RAW_PHI_VALUES:
            assert raw not in blob


def test_partner_sync_is_idempotent(client):
    first = client.post("/api/partners/sync").json()
    events = AuditEvent.objects.count()
    second = client.post("/api/partners/sync").json()
    assert first["created"] == 3
    assert second["created"] == 0
    assert second["processed"] == 3
    assert PartnerMessage.objects.count() == 3
    assert AuditEvent.objects.count() == events


def test_missing_fields_reports_nested_line_fields():
    payload = {"messageType": "x", "donationReference": "D-1", "lines": [{"skuId": "SKU-0001"}]}
    missing = integrations.missing_fields("health_system", payload)
    assert "lines[0].lot" in missing
    assert "lines[0].expiresOn" in missing
    assert "lines[0].quantity" in missing


def test_encryption_failure_rejects_message(client):
    payload = {
        "_meta": {"transport": "plain-http"},
        "messageType": "fulfillment.order.v1",
        "orderReference": "RX-1",
        "pharmacyId": "PH-1",
        "skuId": "SKU-0001",
        "quantity": 5,
        "patientName": "Test Person",
    }
    message, created = integrations.process_message("pharmacy", payload)
    assert created is True
    assert message.status == "rejected"
    assert message.rejection_reason == "transport encryption required"
    assert message_by_partner("pharmacy").reference == "RX-1"
