from fastapi.testclient import TestClient

from tenantdoor import audit, evaluate, intake, policy
from tenantdoor.api import app
from tenantdoor.samples import SAMPLES

client = TestClient(app)


def decide(key):
    text = SAMPLES[key][1]
    spec, _, _ = intake.merge(text, {})
    return policy.decision(policy.check(spec, text))


def test_samples_land_in_three_classes():
    assert [decide(k) for k in ("clean", "approval", "blocked")] == ["self-service", "needs approval", "blocked"]


def test_model_cannot_invent_values():
    spec, source, rejected = intake.merge("A dev box please", {"owner": "boss@example.com", "cpu": 64})
    assert spec.owner == "" and spec.cpu == 4 and len(rejected) == 2 and source["cpu"] == "default"


def test_provision_then_retire(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    s = {"session": "testsession1"}
    got = client.post("/api/request", json={**s, "request": SAMPLES["clean"][1]}).json()
    assert got["decision"] == "self-service" and len(got["steps"]) == 8
    name = client.post("/api/provision", json=s).json()["name"]
    assert client.post("/api/retire", json={**s, "name": name}).status_code == 200
    fleet = client.post("/api/fleet", json=s).json()
    assert fleet["log_intact"] and next(t for t in fleet["tenants"] if t["name"] == name)["state"] == "retired"


def test_approval_needs_someone_else(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    s = {"session": "testsession2"}
    client.post("/api/request", json={**s, "request": SAMPLES["approval"][1]})
    assert client.post("/api/provision", json=s).status_code == 409
    assert client.post("/api/provision", json={**s, "approver": "priya.n@example.com"}).status_code == 409
    assert client.post("/api/provision", json={**s, "approver": "lead@example.com"}).status_code == 200


def test_blocked_cannot_provision(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    s = {"session": "testsession3"}
    assert client.post("/api/request", json={**s, "request": SAMPLES["blocked"][1]}).json()["steps"] == []
    assert client.post("/api/provision", json=s).status_code == 409


def test_tampered_log_is_detected():
    log = []
    audit.append(log, "a", "one")
    audit.append(log, "b", "two")
    log[0]["action"] = "edited"
    assert not audit.intact(log)


def test_eval_reports_its_misses():
    report = evaluate.run()
    assert report["misses"] and set(report["per_class"]) == {"self-service", "needs approval", "blocked"}
