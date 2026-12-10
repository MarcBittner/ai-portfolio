import pytest
from fastapi.testclient import TestClient

from tenantproof import evaluate, isolation, platform, runs, spec
from tenantproof.api import app
from tenantproof.samples import SAMPLES

CLEAN = spec.merge(SAMPLES["clean"][1], {})[0]


def test_eval_passes():
    assert evaluate.run()["ok"]


@pytest.mark.parametrize("fault", list(platform.FAULTS))
def test_each_fault_blocks_the_run(fault):
    result = runs.run(CLEAN, [], fault)
    assert result["status"] == "blocked"
    assert {t["id"] for t in result["tests"] if not t["ok"]} == evaluate.EXPECTED[fault]


def test_deny_everything_fails_the_positive_control():
    tenants = platform.build(CLEAN)
    tenants[CLEAN.name]["network_policy"]["allow_from"] = []
    network = next(r for r in isolation.run(tenants, CLEAN.name) if r["domain"] == "network")
    assert not network["ok"] and "positive control" in network["detail"]


def test_model_cannot_invent_values():
    wanted, _, rejected = spec.merge(SAMPLES["clean"][1], {"vcpu": 4000, "name": "x\"\n}"})
    assert wanted == CLEAN and len(rejected) == 2


def test_evidence_chain_is_stable():
    assert runs.run(CLEAN, [])["evidence"] == runs.run(CLEAN, [])["evidence"]


def test_offboarding_leaves_nothing_behind():
    tenants = platform.inject(platform.build(CLEAN), CLEAN.name, "shared-key")
    out = isolation.offboard(tenants, CLEAN.name)
    assert out["residue"] == [] and CLEAN.name not in out["remaining"]
    assert not any(CLEAN.name in b["member"] for t in tenants.values() for b in t["bindings"])


def test_api_flow(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client = TestClient(app)
    body = {"session": "test-session-1", "request": SAMPLES["clean"][1]}
    assert client.get("/health").json() == {"ok": True}
    assert client.post("/api/approve", json=body).status_code == 409
    assert client.post("/api/run", json=body).json()["status"] == "awaiting approval"
    assert client.post("/api/offboard", json=body).status_code == 409
    assert client.post("/api/approve", json=body).json()["status"].startswith("onboarded")
    assert client.post("/api/offboard", json=body).status_code == 200
    assert "# ADR" in client.post("/api/record", json=body).json()["markdown"]
    assert client.post("/api/run", json={**body, "request": SAMPLES["risky"][1]}).json()["status"] == "blocked"
    assert client.post("/api/approve", json=body).status_code == 409
    assert "<h1>" in client.get("/").text
