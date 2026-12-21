from medication_donation.models import Donation


def bucket_map(report):
    return {b["key"]: (b["lines"], b["units"]) for b in report["buckets"]}


def test_expiry_buckets_cover_active_lines_before_screening(client):
    report = client.get("/api/inventory/expiry").json()
    assert report["today"] == "2026-12-21"
    assert report["skus_total"] == 2000
    assert report["lines_total"] == 14
    assert report["units_total"] == 675
    assert bucket_map(report) == {
        "expired": (1, 15),
        "0_30": (1, 60),
        "31_90": (2, 130),
        "91_180": (2, 155),
        "181_plus": (8, 315),
    }


def test_rejected_lines_leave_the_expiry_tracker(client):
    client.post("/api/screen")
    report = client.get("/api/inventory/expiry").json()
    assert report["lines_total"] == 7
    assert report["units_total"] == 380
    assert bucket_map(report) == {
        "expired": (0, 0),
        "0_30": (0, 0),
        "31_90": (0, 0),
        "91_180": (2, 155),
        "181_plus": (5, 225),
    }


def test_sku_explorer_covers_two_thousand_skus_with_stock_first(client):
    report = client.get("/api/skus?limit=5").json()
    assert report["all"] == 2000
    assert report["stocked"] == 14
    assert report["total"] == 2000
    assert len(report["items"]) == 5
    first = report["items"][0]
    assert first["sku_id"] == "SKU-0005"
    assert first["bucket"] == "expired"
    assert first["days_to_expiry"] == -5

    last_page = client.get("/api/skus?limit=25&offset=1985").json()
    assert len(last_page["items"]) == 15
    assert last_page["items"][-1]["bucket"] == "no_stock"


def test_sku_search_and_bucket_filter(client):
    by_name = client.get("/api/skus?search=Metformin").json()
    assert by_name["total"] == 40
    assert all(item["name"] == "Metformin" for item in by_name["items"])

    by_id = client.get("/api/skus?search=SKU-0007").json()
    assert by_id["total"] == 1
    assert by_id["items"][0]["cold_chain"] is True
    assert by_id["items"][0]["bucket"] == "181_plus"

    expired = client.get("/api/skus?bucket=expired").json()
    assert expired["total"] == 1
    assert expired["items"][0]["sku_id"] == "SKU-0005"

    client.post("/api/screen")
    assert client.get("/api/skus?bucket=expired").json()["total"] == 0
    stocked = client.get("/api/skus").json()
    assert stocked["stocked"] == 7


def test_approved_units_show_up_as_on_hand(client):
    client.post("/api/screen")
    donation = Donation.objects.get(reference="DON-1001")
    line = donation.lines.order_by("line_no").first()
    res = client.post(
        f"/api/donations/{donation.id}/lines/{line.id}/recertify",
        data={"pharmacist": "Dr. Alice Chen", "role": "pharmacist", "decision": "approved"},
        content_type="application/json",
    )
    assert res.status_code == 200
    report = client.get("/api/skus?search=SKU-0001").json()
    item = report["items"][0]
    assert item["on_hand"] == 120
    assert item["days_to_expiry"] == 400
    assert item["bucket"] == "181_plus"
