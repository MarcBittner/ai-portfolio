import pytest
from fastapi.testclient import TestClient

from olsa import selfcheck
from olsa.api import app, svc

client = TestClient(app)
O = {"order_id": "T-1", "customer": "Acme", "subtotal_cents": 5000}


@pytest.fixture(autouse=True)
def _fresh():
    svc.reset()


@pytest.mark.parametrize("name", list(selfcheck.CHECKS))
def test_invariant(name):
    selfcheck.CHECKS[name]()


def test_post_and_replay():
    a = client.post("/api/orders", json=O, headers={"Idempotency-Key": "k"})
    b = client.post("/api/orders", json=O, headers={"Idempotency-Key": "k"})
    assert a.status_code == 201 and b.status_code == 200 and b.json()["replayed"]
    assert len(client.get("/api/state").json()["entries"]) == 3


def test_key_reuse_is_409():
    client.post("/api/orders", json=O, headers={"Idempotency-Key": "k"})
    r = client.post("/api/orders", json={**O, "subtotal_cents": 1}, headers={"Idempotency-Key": "k"})
    assert r.status_code == 409


def test_missing_key_and_bad_body_rejected():
    assert client.post("/api/orders", json=O).status_code == 422
    assert client.post("/api/orders", json={**O, "subtotal_cents": -5}, headers={"Idempotency-Key": "k"}).status_code == 422


def test_checks_endpoint_all_pass():
    r = client.get("/api/checks").json()
    assert r["passed"] == r["total"] == len(selfcheck.CHECKS)


def test_fail_everything_button_value_accepted():
    assert client.post("/api/erp/fail", json={"next_calls": 99}).status_code == 200
    r = client.post("/api/orders", json=O, headers={"Idempotency-Key": "k"})
    assert r.json()["status"] == "failed"
