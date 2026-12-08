import pytest
from fastapi.testclient import TestClient

from idflow import evaluate
from idflow.api import app


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    html = client.get("/").text
    assert "identity-flow-poc-builder" in html and "Try this" in html


def test_customers_lists_three():
    d = client.get("/customers").json()
    assert [c["id"] for c in d["customers"]] == [
        "retail-passwordless", "b2b-saas-federation", "lending-agent-assistant"]
    assert all("Call notes" in c["notes"] for c in d["customers"]) and d["gateway"] is False


def test_generate_ready_and_not_ready():
    r = client.post("/generate", json={"customer": "retail-passwordless"}).json()
    assert r["status"] == "READY" and len(r["plan"]["logins"]) == 4
    bad = client.post("/generate", json={"customer": "lending-agent-assistant"}).json()
    assert bad["status"] == "NOT READY"
    assert bad["analysis"]["findings"][0]["code"] == "scope_escalation"


def test_fix_and_exchange_endpoints():
    f = client.post("/fix", json={"customer": "lending-agent-assistant",
                                  "code": "scope_escalation"}).json()
    assert f["after"]["status"] == "READY"
    assert client.post("/fix", json={"customer": "retail-passwordless"}).status_code == 422
    x = client.post("/exchange", json={"customer": "retail-passwordless", "user": "u2",
                                       "requested": ["orders:read", "payments:write"]}).json()
    assert x["issued"] == ["orders:read"] and "payments:write" in x["denied"]
    assert client.post("/exchange", json={"customer": "retail-passwordless", "user": "zz",
                                          "requested": []}).status_code == 404
    assert client.post("/analyze", json={"customer": "nope"}).status_code == 404


def test_eval_gates_pass_and_cover_every_case():
    e = client.get("/eval").json()
    assert e["passed"] and len(e["cases"]) == 21
    assert all(c["recall"] == 1.0 and c["precision"] == 1.0 for c in e["classes"])
    assert evaluate.run() is evaluate.run()
