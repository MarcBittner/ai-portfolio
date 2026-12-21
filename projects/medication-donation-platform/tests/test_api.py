from medication_donation.models import AuditEvent, Donation, Sku


def post_json(client, url, payload):
    return client.post(url, data=payload, content_type="application/json")


def test_health_and_index(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"ok": True, "donations": 4, "skus": 2000, "state_rules": 51, "audit_chain_ok": True}
    index = client.get("/")
    assert index.status_code == 200
    assert 'id="root"' in index.content.decode()
    assert "/static/app.js" in index.content.decode()


def test_rules_endpoints(client):
    listing = client.get("/api/rules").json()
    assert listing["count"] == 51
    assert listing["rule_version"] == "2026.12"
    texas = client.get("/api/rules/TX").json()
    assert texas["name"] == "Texas"
    assert texas["min_shelf_life_days"] == 90
    assert client.get("/api/rules/ZZ").status_code == 404

    result = post_json(
        client,
        "/api/rules/evaluate",
        {"state": "NY", "days_to_expiry": 120, "interstate": True, "donor_registered": True},
    ).json()
    assert result["decision"] == "reject"
    failed = {c["code"] for c in result["checks"] if not c["passed"]}
    assert failed == {"SHELF_LIFE"}

    result = post_json(
        client, "/api/rules/evaluate", {"state": "HI", "days_to_expiry": 200, "interstate": True}
    ).json()
    assert result["decision"] == "reject"
    assert {c["code"] for c in result["checks"] if not c["passed"]} == {"INTERSTATE_TRANSFER"}

    assert post_json(client, "/api/rules/evaluate", {"state": "XX"}).status_code == 404
    assert post_json(client, "/api/rules/evaluate", {"state": "OH", "days_to_expiry": "abc"}).status_code == 400


def test_create_donation_validates_and_creates_structured_intake(client):
    sample = client.get("/api/sample-donation").json()
    assert len(sample["lines"]) == 3

    bad = post_json(
        client,
        "/api/donations",
        {"donor_name": "", "donor_state": "OH", "destination_state": "ZZ", "lines": []},
    )
    assert bad.status_code == 400
    error = bad.json()["error"]
    assert error["code"] == "validation_error"
    assert "donor_name" in error["fields"]
    assert "destination_state" in error["fields"]
    assert "lines" in error["fields"]

    unknown_sku = post_json(
        client,
        "/api/donations",
        {
            **sample,
            "lines": [{**sample["lines"][0], "sku_id": "SKU-9999"}],
        },
    )
    assert unknown_sku.status_code == 400
    assert unknown_sku.json()["error"]["fields"] == ["lines[0].sku_id"]

    created = post_json(client, "/api/donations", sample)
    assert created.status_code == 201
    donation = created.json()["donation"]
    assert donation["reference"] == "DON-1005"
    assert donation["status"] == "intake"
    assert donation["intake_channel"] == "portal"
    assert len(donation["lines"]) == 3
    assert AuditEvent.objects.filter(kind="donation.created").count() == 1

    second = post_json(client, "/api/donations", sample).json()["donation"]
    assert second["reference"] == "DON-1006"
    listing = client.get("/api/donations").json()
    assert listing["count"] == 6


def test_overview_reflects_screening_and_recertification(client):
    before = client.get("/api/overview").json()
    assert before["intake"] == 4
    assert before["lines_pending_recertification"] == 0
    assert before["skus_tracked"] == 2000
    assert before["state_rules"] == 51
    assert before["audit_chain_ok"] is True

    client.post("/api/screen")
    after_screen = client.get("/api/overview").json()
    assert after_screen["intake"] == 0
    assert after_screen["screened"] == 3
    assert after_screen["rejected_donations"] == 1
    assert after_screen["lines_pending_recertification"] == 7

    donation = Donation.objects.get(reference="DON-1001")
    line = donation.lines.order_by("line_no").first()
    post_json(
        client,
        f"/api/donations/{donation.id}/lines/{line.id}/recertify",
        {"pharmacist": "Dr. Alice Chen", "role": "pharmacist", "decision": "approved"},
    )
    after_recert = client.get("/api/overview").json()
    assert after_recert["lines_available"] == 1
    assert after_recert["units_available"] == 120
    assert after_recert["lines_pending_recertification"] == 6


def test_bad_paging_and_screen_not_found(client):
    assert client.get("/api/skus?limit=abc").status_code == 400
    assert client.post("/api/donations/9999/screen").status_code == 404
    missing_line = client.post("/api/donations/1/lines/9999/recertify", data="{}", content_type="application/json")
    assert missing_line.status_code == 404


def test_reset_restores_the_seeded_state(client):
    client.post("/api/screen")
    client.post("/api/partners/sync")
    sample = client.get("/api/sample-donation").json()
    post_json(client, "/api/donations", sample)
    assert Donation.objects.count() == 5

    reset = client.post("/api/reset")
    assert reset.status_code == 200
    assert Donation.objects.count() == 4
    assert Sku.objects.count() == 2000
    assert Donation.objects.filter(status="intake").count() == 4
    assert AuditEvent.objects.count() == 1
    assert client.get("/api/partners/messages").json()["count"] == 0
