import pytest
from fastapi.testclient import TestClient

from taxdesk.app import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def docs():
    return {d["id"]: d for d in client.get("/api/state").json()["documents"]}


def post(doc_id):
    return client.post(f"/api/documents/{doc_id}/post")


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Indirect tax" in client.get("/").text


def test_seeded_exceptions():
    found = {k: v["issue"] for k, v in docs().items() if v["issue"]}
    assert found == {"INV-1002": "certificate", "INV-1004": "mismatch", "INV-1006": "no_rule"}
    assert docs()["INV-1004"]["tax"] == "1150.00"
    assert docs()["INV-1003"]["tax"] == "0.00"


def test_blocked_document_does_not_post():
    assert post("INV-1002").status_code == 409


def test_certificate_clears_exception():
    url = "/api/documents/INV-1002/certificate"
    assert client.post(url, json={"number": "X", "expires": "2026-01-01"}).status_code == 422
    assert client.post(url, json={"number": "X", "expires": "2028-12-31"}).status_code == 200
    assert docs()["INV-1002"]["status"] == "ready"


def test_timeout_then_retry_posts_once():
    assert post("INV-1005").status_code == 504
    assert docs()["INV-1005"]["issue"] == "unposted"
    assert post("INV-1005").json()["replayed"] is False
    assert post("INV-1005").json()["replayed"] is True


def test_rule_change_needs_second_person_and_clears_exception():
    body = {"jurisdiction": "US-IL", "product": "Object storage", "tax_type": "sales tax", "rate": "6.25",
            "effective": "2026-12-01", "author": "Sam"}
    change = client.post("/api/changes", json=body).json()
    assert [r["id"] for r in change["regression"]["changed"]] == ["INV-1006"]
    url = f"/api/changes/{change['id']}/approve"
    assert client.post(url, json={"name": "sam"}).status_code == 403
    assert client.post(url, json={"name": "Riley"}).status_code == 200
    assert docs()["INV-1006"]["issue"] == "mismatch"
    client.post("/api/documents/INV-1006/reissue", json={})
    assert post("INV-1006").json()["tax"] == "1125.00"


@pytest.mark.parametrize("rate", ["nan", "Infinity", "-1", "abc"])
def test_bad_rate_rejected(rate):
    body = {"jurisdiction": "DE", "product": "GPU compute", "tax_type": "VAT", "rate": rate,
            "effective": "2026-12-01", "author": "Sam"}
    assert client.post("/api/changes", json=body).status_code == 422
