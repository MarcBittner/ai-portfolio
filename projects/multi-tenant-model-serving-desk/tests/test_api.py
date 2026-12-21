import time

import pytest
from fastapi.testclient import TestClient

from modelserve import api, jobs
from modelserve.tenants import UsageMeter

A = {"X-API-Key": "demo-key-alpha"}
B = {"X-API-Key": "demo-key-beta"}
D = {"mol_weight": 300, "logp": 2, "hbd": 2, "hba": 4, "tpsa": 60}


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    api.usage = UsageMeter()
    api.store = jobs.JobStore()
    monkeypatch.setattr(jobs, "ROW_SECONDS", 0.001)
    monkeypatch.setattr(jobs, "BACKOFF", 0.001)


@pytest.fixture
def c():
    with TestClient(api.app) as client:
        yield client


def wait(c, h, jid):
    for _ in range(300):
        j = c.get(f"/v2/jobs/{jid}", headers=h).json()
        if j["state"] in ("done", "partial"):
            return j
        time.sleep(0.01)
    raise AssertionError("job did not finish")


def test_auth_required(c):
    assert c.post("/v2/predict", json={"sample_id": "x", "descriptors": D}).status_code == 401
    assert c.post("/v2/predict", headers={"X-API-Key": "nope"}, json={"sample_id": "x", "descriptors": D}).status_code == 401


def test_versioned_contracts_differ(c):
    v1 = c.post("/v1/predict", headers=A, json=D)
    v2 = c.post("/v2/predict", headers=A, json={"sample_id": "x", "descriptors": D})
    assert v1.headers["deprecation"] == "true" and set(v1.json()) == {"logS"}
    assert {"interval", "class", "model_version", "sample_id"} <= set(v2.json())


def test_validation_names_the_field(c):
    r = c.post("/v2/predict", headers=A, json={"sample_id": "x", "descriptors": {**D, "logp": 99}})
    assert r.status_code == 422 and "logp" in str(r.json())
    assert c.post("/v1/predict", headers=A, json={**D, "extra": 1}).status_code == 422


def test_usage_and_quota(c):
    c.post("/v2/predict", headers=B, json={"sample_id": "x", "descriptors": D})
    u = c.get("/v2/usage", headers=B).json()
    assert u["rows"] == 1 and u["by_version"] == {"2": 1}
    assert c.get("/v2/usage", headers=A).json()["rows"] == 0
    rows = [{"sample_id": f"r{i}", "descriptors": D} for i in range(61)]
    r = c.post("/v2/jobs", headers=B, json={"rows": rows})
    assert r.status_code == 429


def test_batch_partial_failure_and_recovery(c):
    rows = c.get("/api/sample-batch").json()["rows"]
    r = c.post("/v2/jobs", headers=A, json={"rows": rows})
    assert r.status_code == 202
    j = wait(c, A, r.json()["id"])
    assert j["state"] == "partial" and j["failed"] == 3 and j["done"] == len(rows) - 3
    by = {x["sample_id"]: x for x in j["rows"]}
    flaky = next(x for k, x in by.items() if k.endswith("-flaky"))
    assert flaky["status"] == "ok" and flaky["attempts"] == 3 and flaky["error"] is None
    assert by["S028-poison"]["error"].startswith("permanent")
    assert c.post(f"/v2/jobs/{j['id']}/retry-failed", headers=A).json()["requeued"] == 3
    j2 = wait_runs(c, j["id"], 2)
    assert j2["failed"] == 1 and j2["done"] == len(rows) - 1


def wait_runs(c, jid, runs):
    for _ in range(300):
        j = c.get(f"/v2/jobs/{jid}", headers=A).json()
        if j["runs"] == runs and j["state"] in ("done", "partial"):
            return j
        time.sleep(0.01)
    raise AssertionError


def test_tenant_isolation(c):
    jid = c.post("/v2/jobs", headers=A, json={"rows": [{"sample_id": "a", "descriptors": D}]}).json()["id"]
    assert c.get(f"/v2/jobs/{jid}", headers=B).status_code == 404
    assert c.post(f"/v2/jobs/{jid}/retry-failed", headers=B).status_code == 404
    assert c.get("/v2/jobs", headers=B).json() == []


def test_idempotency_key_does_not_double_charge(c):
    body = {"rows": [{"sample_id": "a", "descriptors": D}]}
    h = {**A, "Idempotency-Key": "k1"}
    first = c.post("/v2/jobs", headers=h, json=body).json()
    again = c.post("/v2/jobs", headers=h, json=body).json()
    assert first["id"] == again["id"] and again["created"] is False
    assert c.get("/v2/usage", headers=A).json()["rows"] == 1
