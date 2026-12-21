import asyncio

import pytest
from fastapi.testclient import TestClient

from llmqueue.api import create_app
from llmqueue.live import Service


@pytest.fixture
def parts():
    svc = Service(delay=0)
    return svc, TestClient(create_app(svc, start_worker=False))


def test_idempotency_key_returns_same_job(parts):
    _, c = parts
    a = c.post("/v1/jobs", json={"prompt": "hello world"}, headers={"Idempotency-Key": "k1"})
    b = c.post("/v1/jobs", json={"prompt": "hello world"}, headers={"Idempotency-Key": "k1"})
    assert a.status_code == 202 and b.status_code == 200
    assert a.json()["id"] == b.json()["id"] and b.json()["replayed"] is True


def test_idempotency_key_is_scoped_per_tenant(parts):
    _, c = parts
    a = c.post("/v1/jobs", json={"tenant": "a", "prompt": "x"}, headers={"Idempotency-Key": "k"})
    b = c.post("/v1/jobs", json={"tenant": "b", "prompt": "x"}, headers={"Idempotency-Key": "k"})
    assert a.json()["id"] != b.json()["id"]


def test_worker_completes_job(parts):
    svc, c = parts
    job = c.post("/v1/jobs", json={"prompt": "summarise this paragraph please"}).json()
    asyncio.run(svc.work_once())
    got = c.get(f"/v1/jobs/{job['id']}").json()
    assert got["status"] == "done" and got["result"]["model"].startswith("simulated")


def test_rate_limit_returns_429_with_retry_after(parts):
    _, c = parts
    codes = [c.post("/v1/jobs", json={"tenant": "burst", "prompt": "x"}).status_code for _ in range(8)]
    assert codes[:5] == [202] * 5 and 429 in codes
    r = c.post("/v1/jobs", json={"tenant": "burst", "prompt": "x"})
    assert int(r.headers["Retry-After"]) >= 1


def test_validation_and_unknown_job(parts):
    _, c = parts
    assert c.post("/v1/jobs", json={"prompt": ""}).status_code == 422
    assert c.post("/v1/jobs", json={"tenant": "Bad Tenant", "prompt": "x"}).status_code == 422
    assert c.get("/v1/jobs/nope").status_code == 404


def test_simulate_and_infra_endpoints(parts):
    _, c = parts
    r = c.post("/v1/simulate", json={"jobs": 50}).json()
    assert r["completed"] + r["dead_lettered"] == 50
    assert c.post("/v1/simulate", json={"jobs": 999999}).status_code == 422
    plan = c.post("/v1/infra", json={"sloppy": True}).json()
    assert plan["lint_failed"] == 7 and "network.tf" in plan["files"]
    assert c.post("/v1/infra", json={}).json()["lint_failed"] == 0
    assert c.get("/health").json() == {"status": "ok"}
