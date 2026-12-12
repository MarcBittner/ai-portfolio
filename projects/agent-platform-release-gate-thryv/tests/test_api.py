import pytest
from fastapi.testclient import TestClient

from feature_platform import api, llm
from feature_platform.engine import Platform


@pytest.fixture
def client():
    api.platform = Platform()
    return TestClient(api.app)


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "AI platform release desk" in client.get("/").text


def test_gate_then_promote_flow(client):
    assert client.post("/api/versions/v2/promote").status_code == 409
    assert client.post("/api/versions/v2/gate").json()["passed"] is True
    assert client.post("/api/versions/v2/promote").json() == {"production": "v2"}
    s = client.get("/api/state").json()
    assert s["production"] == "v2" and {t["tenant"]: t["effective"] for t in s["tenants"]}["pine-logistics"] == "v1"


def test_blocked_promotion_is_403_with_reasons(client):
    assert client.post("/api/versions/v3/gate").json()["passed"] is False
    r = client.post("/api/versions/v3/promote")
    assert r.status_code == 403 and "recall drop" in r.json()["detail"]


def test_new_version_validation_and_unknown(client):
    assert client.post("/api/versions", json={"text": "short"}).status_code == 422
    assert client.post("/api/versions/v99/gate").status_code == 404
    v = client.post("/api/versions", json={"text": "- pay: salary, bonus, raise\n" * 3, "note": "n"}).json()
    assert v["version"] == "v4" and v["status"] == "candidate"


def test_classify_and_usage(client):
    r = client.post("/api/classify", json={"tenant": "orchid-health", "text": "I earn less than my peers"}).json()
    assert r["version"] == "v1" and r["tier"] == "offline"
    assert client.post("/api/classify", json={"tenant": "nobody", "text": "x"}).status_code == 404
    assert client.get("/api/usage").json()["by_tenant"][0]["calls"] == 1


def test_budget_exhausted_is_429(client):
    client.post("/api/simulate", json={"days": 7})
    r = client.post("/api/classify", json={"tenant": "delta-retail", "text": "x"})
    assert r.status_code == 429 and "monthly budget" in r.json()["detail"]


def test_tenant_key_isolation(client):
    keys = client.get("/api/tenant-keys").json()
    client.post("/api/simulate", json={"days": 1})
    ok = client.get("/api/tenant/usage", params={"tenant": "orchid-health"}, headers={"x-tenant-key": keys["orchid-health"]})
    assert ok.status_code == 200 and [r["tenant"] for r in ok.json()["by_tenant"]] == ["orchid-health"]
    bad = client.get("/api/tenant/usage", params={"tenant": "pine-logistics"}, headers={"x-tenant-key": keys["orchid-health"]})
    assert bad.status_code == 403
    assert client.get("/api/tenant/usage", params={"tenant": "pine-logistics"}).status_code == 403


def test_pin_and_unpin(client):
    client.post("/api/tenants/orchid-health/pin", json={"version": "v3"})
    assert client.post("/api/classify", json={"tenant": "orchid-health", "text": "x"}).json()["version"] == "v3"
    client.post("/api/tenants/orchid-health/pin", json={"version": None})
    assert client.post("/api/classify", json={"tenant": "orchid-health", "text": "x"}).json()["version"] == "v1"
    assert client.post("/api/tenants/orchid-health/pin", json={"version": "v77"}).status_code == 404


def test_live_classify_uses_gateway_and_degrades(client, monkeypatch):
    monkeypatch.setattr(llm, "label_comment", lambda p, c, v="": {"text": "pay", "tier": "fallback", "label": "Qwen on CPU",
                                                                  "prompt_tokens": 90, "completion_tokens": 1})
    r = client.post("/api/classify", json={"tenant": "orchid-health", "text": "x", "live": True}).json()
    assert (r["label"], r["tier"], r["prompt_tokens"]) == ("pay", "fallback", 90)
    monkeypatch.setattr(llm, "label_comment", lambda p, c, v="": {"text": "", "label": "gateway unreachable"})
    r = client.post("/api/classify", json={"tenant": "orchid-health", "text": "x", "live": True}).json()
    assert r["tier"] == "offline" and "gateway unreachable" in r["tier_note"]


def test_live_check_counts(client, monkeypatch):
    monkeypatch.setattr(llm, "label_comment", lambda p, c, v="": {"text": "workload", "tier": "fallback", "label": "l"})
    r = client.post("/api/versions/v2/live-check").json()
    assert r["n"] == 6 and r["answered"] == 6 and 0 <= r["correct"] <= 6


def test_gateway_client_without_url(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert llm.label_comment("p", "c")["text"] == ""
