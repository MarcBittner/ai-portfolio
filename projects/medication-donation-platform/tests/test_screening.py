from medication_donation.models import (
    AuditEvent,
    Donation,
    DonationLine,
    ScreeningRun,
    Sku,
    StateRule,
)


def donation(ref: str) -> Donation:
    return Donation.objects.get(reference=ref)


def test_seed_builds_catalogue_rules_and_four_intake_donations(client):
    assert Sku.objects.count() == 2000
    assert StateRule.objects.count() == 51
    assert Donation.objects.count() == 4
    assert Donation.objects.filter(status="intake").count() == 4
    assert DonationLine.objects.count() == 14
    assert AuditEvent.objects.filter(kind="platform.seeded").count() == 1


def test_screen_all_explains_every_line(client):
    res = client.post("/api/screen").json()
    assert res["screened"] == 4
    assert res["created"] == 4
    assert ScreeningRun.objects.count() == 4

    first = donation("DON-1001")
    assert first.status == "screened"
    assert first.screening_runs.get().summary == {
        "lines": 4,
        "pass": 2,
        "quarantine": 0,
        "reject": 2,
        "failed_rules": {"CONTROLLED_SUBSTANCE": 1, "SHELF_LIFE": 1},
    }
    outcomes = list(first.lines.order_by("line_no").values_list("screen_outcome", "recert_status"))
    assert outcomes == [("pass", "pending"), ("pass", "pending"), ("reject", "rejected"), ("reject", "rejected")]

    second = donation("DON-1002")
    assert second.screening_runs.get().summary == {
        "lines": 5,
        "pass": 1,
        "quarantine": 2,
        "reject": 2,
        "failed_rules": {"COLD_CHAIN": 1, "EXPIRED": 1, "RECALL_HOLD": 1, "SHELF_LIFE": 2},
    }

    third = donation("DON-1003")
    assert third.status == "rejected"
    assert third.screening_runs.get().summary["reject"] == 2
    assert third.screening_runs.get().summary["failed_rules"] == {"INTERSTATE_TRANSFER": 2}

    fourth = donation("DON-1004")
    assert fourth.status == "screened"
    assert fourth.screening_runs.get().summary == {
        "lines": 3,
        "pass": 0,
        "quarantine": 2,
        "reject": 1,
        "failed_rules": {"DONOR_REGISTRATION": 3, "SHELF_LIFE": 1},
    }


def test_screening_twice_records_nothing_new(client):
    first_id = donation("DON-1001").id
    first = client.post(f"/api/donations/{first_id}/screen").json()
    assert first["created"] is True
    events_before = AuditEvent.objects.count()
    second = client.post(f"/api/donations/{first_id}/screen").json()
    assert second["created"] is False
    assert second["screening_id"] == first["screening_id"]
    assert ScreeningRun.objects.filter(donation_id=first_id).count() == 1
    assert AuditEvent.objects.count() == events_before


def test_recertify_requires_screening_first(client):
    line = donation("DON-1001").lines.order_by("line_no").first()
    res = client.post(
        f"/api/donations/{line.donation_id}/lines/{line.id}/recertify",
        data={"pharmacist": "Dr. Alice Chen", "role": "pharmacist", "decision": "approved"},
        content_type="application/json",
    )
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "not_screened"


def test_only_a_pharmacist_can_recertify(client):
    client.post("/api/screen")
    d = donation("DON-1001")
    line = d.lines.order_by("line_no").first()
    url = f"/api/donations/{d.id}/lines/{line.id}/recertify"
    refused = client.post(
        url,
        data={"pharmacist": "Sam Tech", "role": "technician", "decision": "approved"},
        content_type="application/json",
    )
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "role_required"
    line.refresh_from_db()
    assert line.recert_status == "pending"
    assert AuditEvent.objects.filter(kind="recertification.refused").count() == 1

    approved = client.post(
        url,
        data={"pharmacist": "Dr. Alice Chen", "role": "pharmacist", "decision": "approved"},
        content_type="application/json",
    )
    assert approved.status_code == 200
    line.refresh_from_db()
    assert line.recert_status == "approved"
    assert line.recertified_by == "Dr. Alice Chen"
    assert line.recertified_at is not None
    assert AuditEvent.objects.filter(kind="line.recertified").count() == 1


def test_rule_rejected_lines_are_locked(client):
    client.post("/api/screen")
    d = donation("DON-1001")
    rejected_line = d.lines.get(line_no=3)
    res = client.post(
        f"/api/donations/{d.id}/lines/{rejected_line.id}/recertify",
        data={"pharmacist": "Dr. Alice Chen", "role": "pharmacist", "decision": "approved"},
        content_type="application/json",
    )
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "rule_rejected"
    rejected_line.refresh_from_db()
    assert rejected_line.recert_status == "rejected"


def test_recertify_validates_name_and_decision(client):
    client.post("/api/screen")
    d = donation("DON-1001")
    line = d.lines.order_by("line_no").first()
    url = f"/api/donations/{d.id}/lines/{line.id}/recertify"
    blank = client.post(
        url, data={"pharmacist": "  ", "role": "pharmacist", "decision": "approved"}, content_type="application/json"
    )
    assert blank.status_code == 400
    assert blank.json()["error"]["code"] == "pharmacist_required"
    bad = client.post(
        url,
        data={"pharmacist": "Dr. Alice Chen", "role": "pharmacist", "decision": "maybe"},
        content_type="application/json",
    )
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "bad_decision"


def test_changed_line_is_rescreened_and_previous_approval_is_reset(client):
    client.post("/api/screen")
    d = donation("DON-1001")
    line = d.lines.order_by("line_no").first()
    client.post(
        f"/api/donations/{d.id}/lines/{line.id}/recertify",
        data={"pharmacist": "Dr. Alice Chen", "role": "pharmacist", "decision": "approved"},
        content_type="application/json",
    )
    line.refresh_from_db()
    assert line.recert_status == "approved"
    line.quantity = 50
    line.save()
    res = client.post(f"/api/donations/{d.id}/screen").json()
    assert res["created"] is True
    line.refresh_from_db()
    assert line.screen_outcome == "pass"
    assert line.recert_status == "pending"
    assert line.recertified_by == ""
    assert ScreeningRun.objects.filter(donation=d).count() == 2
