from __future__ import annotations

import pytest

from channelhub import fixes, seed
from conftest import listing, product

CHANNELS = ["meridian", "birchline", "tallowpost", "quillhaus"]


def test_seed_catalog_is_twenty_products_in_two_categories(client):
    prods = client.get("/api/products").json()["products"]
    assert len(prods) == 20
    assert {p["category"] for p in prods} == {"Lighting", "Kitchen"}
    assert all(len(p["listings"]) == 4 for p in prods)


def test_seed_has_the_scripted_listing_errors(client):
    errors = {
        (p["sku"], ch)
        for p in client.get("/api/products").json()["products"]
        for ch, row in p["listings"].items()
        if row["status"] == "error"
    }
    assert errors == {
        ("LMP-104", "tallowpost"),
        ("LMP-108", "meridian"),
        ("LMP-108", "tallowpost"),
        ("KIT-203", "meridian"),
        ("KIT-203", "tallowpost"),
        ("KIT-207", "quillhaus"),
    }


def test_seed_titles_and_upcs():
    assert len(seed.LONG_TITLE) == 94
    prods = seed.products()
    assert len(prods) == 20
    assert len({p["upc"] for p in prods}) == 20


def test_edit_fans_out_to_four_channels(client):
    r = client.patch("/api/products/LMP-102?wait=1", json={"price_cents": 13900, "qty": 11})
    assert r.status_code == 200 and r.json()["queued"] == 4
    for ch in CHANNELS:
        row = listing(client, "LMP-102", ch)
        assert row["status"] == "live"
        assert row["channel_price_cents"] == 13900 and row["channel_qty"] == 11


def test_queue_coalesces_repeated_edits(client):
    client.patch("/api/products/LMP-102", json={"qty": 12})
    again = client.patch("/api/products/LMP-102", json={"qty": 13})
    assert again.json()["queued"] == 0
    assert client.get("/api/queue").json()["depth"] == 4


def test_edit_unknown_sku_and_empty_edit(client):
    assert client.patch("/api/products/NOPE", json={"qty": 1}).status_code == 404
    assert client.patch("/api/products/LMP-102", json={}).status_code == 422


def test_blanking_a_required_field_surfaces_a_channel_error(client):
    client.patch("/api/products/LMP-105?wait=1", json={"brand": ""})
    row = listing(client, "LMP-105", "meridian")
    assert row["status"] == "error"
    assert row["error"][0]["field"] == "brand"
    assert listing(client, "LMP-105", "birchline")["status"] == "live"


def test_publish_all_leaves_only_data_errors(client):
    client.post("/api/publish-all?wait=1")
    errs = [
        (p["sku"], ch)
        for p in client.get("/api/products").json()["products"]
        for ch, row in p["listings"].items()
        if row["status"] == "error"
    ]
    assert len(errs) == 6
    q = client.get("/api/queue").json()
    assert q["depth"] == 0 and q["listing_errors"] == 6


def _error_job(client, sku, channel):
    return listing(client, sku, channel)["job_id"]


def test_missing_weight_gets_a_validated_rules_fix_and_retry_passes(client):
    job = _error_job(client, "LMP-104", "tallowpost")
    s = client.post(f"/api/jobs/{job}/suggest").json()
    assert s["source"] == "rules" and s["tier"] == "Rules engine (no model)"
    assert s["valid"] is True and 1 <= s["proposal"]["weight_g"] <= 70000
    r = client.post(f"/api/jobs/{job}/fix?wait=1", json={"fix": s["proposal"]})
    assert r.status_code == 200
    assert listing(client, "LMP-104", "tallowpost")["status"] == "live"
    assert product(client, "LMP-104")["weight_g"] == s["proposal"]["weight_g"]


def test_long_title_is_shortened_to_the_channel_limit(client):
    job = _error_job(client, "KIT-203", "tallowpost")
    s = client.post(f"/api/jobs/{job}/suggest").json()
    assert s["valid"] is True and len(s["proposal"]["title"]) <= 60
    client.post(f"/api/jobs/{job}/fix?wait=1", json={"fix": s["proposal"]})
    assert listing(client, "KIT-203", "tallowpost")["status"] == "live"
    assert listing(client, "KIT-203", "meridian")["status"] == "live"


def test_colour_and_check_digit_fixes(client):
    colour = _error_job(client, "KIT-207", "quillhaus")
    s = client.post(f"/api/jobs/{colour}/suggest").json()
    assert s["proposal"] == {"color": "grey"} and s["valid"] is True
    upc = _error_job(client, "LMP-108", "meridian")
    u = client.post(f"/api/jobs/{upc}/suggest").json()
    assert u["valid"] is True and len(u["proposal"]["upc"]) == 12
    client.post(f"/api/jobs/{upc}/fix?wait=1", json={"fix": u["proposal"]})
    assert listing(client, "LMP-108", "meridian")["status"] == "live"
    assert listing(client, "LMP-108", "tallowpost")["status"] == "live"


def test_invalid_ai_fix_is_rejected_by_the_channel_rules(client, monkeypatch):
    monkeypatch.setattr("channelhub.llm.chat", lambda *a, **k: '{"weight_g": -40}')
    job = _error_job(client, "LMP-104", "tallowpost")
    s = client.post(f"/api/jobs/{job}/suggest?model=1").json()
    assert s["source"] == "model" and s["valid"] is False
    assert s["remaining_issues"][0]["field"] == "weight_g"
    r = client.post(f"/api/jobs/{job}/fix", json={"fix": {"weight_g": -40}})
    assert r.status_code == 422 and r.json()["rejected"] is True
    assert listing(client, "LMP-104", "tallowpost")["status"] == "error"
    assert product(client, "LMP-104")["weight_g"] == 0


def test_valid_model_proposal_is_accepted(client, monkeypatch):
    monkeypatch.setattr("channelhub.llm.chat", lambda *a, **k: 'Sure: {"weight_g": 1800, "bogus": 1}')
    job = _error_job(client, "LMP-104", "tallowpost")
    s = client.post(f"/api/jobs/{job}/suggest?model=1").json()
    assert s["valid"] is True and s["proposal"] == {"weight_g": 1800}


def test_model_unavailable_uses_the_rules_engine(client, monkeypatch):
    monkeypatch.setattr("channelhub.llm.chat", lambda *a, **k: None)
    job = _error_job(client, "LMP-104", "tallowpost")
    s = client.post(f"/api/jobs/{job}/suggest?model=1").json()
    assert s["source"] == "rules" and s["valid"] is True


def test_fix_on_a_live_listing_is_refused(client):
    job = _error_job(client, "LMP-104", "tallowpost")
    client.post(f"/api/jobs/{job}/fix?wait=1", json={"fix": {"weight_g": 900}})
    assert client.post(f"/api/jobs/{job}/suggest").status_code == 409


def test_manual_retry_after_editing_the_product(client):
    job = _error_job(client, "KIT-207", "quillhaus")
    client.patch("/api/products/KIT-207", json={"color": "grey"})
    r = client.post(f"/api/jobs/{job}/retry?wait=1")
    assert r.status_code == 200
    assert listing(client, "KIT-207", "quillhaus")["status"] == "live"


def test_each_visitor_gets_their_own_state(client):
    from fastapi.testclient import TestClient

    from channelhub.api import app

    other = TestClient(app)
    client.patch("/api/products/LMP-102", json={"title": "Changed Title"})
    assert product(other, "LMP-102")["title"] == "Walnut Floor Lamp"


def test_reset_restores_the_seed(client):
    client.patch("/api/products/LMP-102?wait=1", json={"title": "Changed Title"})
    assert client.post("/api/reset").status_code == 200
    assert product(client, "LMP-102")["title"] == "Walnut Floor Lamp"


@pytest.mark.parametrize(
    ("title", "limit", "expected_max"),
    [(seed.LONG_TITLE, 60, 60), (seed.LONG_TITLE, 80, 80), ("Short", 60, 5)],
)
def test_shorten_respects_the_limit(title, limit, expected_max):
    out = fixes._shorten(title, limit)
    assert len(out) <= expected_max and title.startswith(out)


def test_queue_counts_listings_not_publish_jobs(client):
    client.get("/api/products")
    q = client.get("/api/queue").json()
    assert q["listings_total"] == 80
    assert q["listings_live"] == 80 - q["listing_errors"]
    client.post("/api/publish-all?wait=1")
    q = client.get("/api/queue").json()
    assert q["listings_total"] == 80 and q["listings_live"] == 80 - q["listing_errors"]
