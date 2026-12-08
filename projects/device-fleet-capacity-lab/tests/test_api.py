import pytest
from fastapi.testclient import TestClient

from devicefleet import api, gateway

c = TestClient(api.app)


def test_health_and_page():
    assert c.get("/health").json()["status"] == "ok"
    assert "Device fleet capacity lab" in c.get("/").text


def test_simulate_default_and_custom_plan():
    r = c.post("/api/simulate", json={"scenario": "steady"}).json()
    assert r["pass"] and len(r["pools"]) == 3 and len(r["pools"][0]["queue"]) == 90
    big = c.post("/api/simulate", json={"scenario": "launch", "plan": {"ios_hosts": 16, "android_hosts": 20, "build_hosts": 40, "warm_pct": 20}}).json()
    assert big["pass"]


def test_simulate_rejects_bad_input():
    assert c.post("/api/simulate", json={"scenario": "nope"}).status_code == 404
    assert c.post("/api/simulate", json={"scenario": "steady", "plan": {"ios_hosts": 500}}).status_code == 422


def test_capacity_endpoint():
    d = c.get("/api/capacity?growth=25").json()
    assert d["roadmap"][0]["late"] and len(d["model_vs_sim"]) == 6
    assert c.get("/api/capacity?growth=900").status_code == 422


def test_propose_offline_is_labelled_and_passes():
    d = c.post("/api/propose", json={"scenario": "launch"}).json()
    assert d["proposal"]["tier"] == "offline" and d["code_tuner"]["pass"] and not d["baseline"]["pass"]


def test_memo_offline_verified():
    d = c.post("/api/memo", json={"scenario": "launch", "growth": 25}).json()
    assert d["memo"]["valid"] and d["memo"]["tier"] == "offline" and len(d["memo"]["lines"]) == 3


@pytest.fixture
def fake_gateway(monkeypatch):
    def install(text):
        monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
        monkeypatch.setattr(gateway, "chat", lambda *a, **k: (text, "fallback", "Qwen2.5-3B on CPU"))
    return install


def test_model_plan_is_graded_by_the_simulator(fake_gateway):
    fake_gateway('{"ios_hosts":2,"android_hosts":2,"build_hosts":2,"warm_pct":0,"queue_cap":0}')
    d = c.post("/api/propose", json={"scenario": "steady", "engine": "llm"}).json()
    assert d["proposal"]["source"] == "model" and d["proposal"]["tier"] == "fallback"
    assert not d["model"]["pass"]


def test_model_plan_out_of_bounds_is_rejected(fake_gateway):
    fake_gateway('{"ios_hosts":500}')
    d = c.post("/api/propose", json={"scenario": "steady", "engine": "llm"}).json()
    assert d["proposal"]["source"] == "code_tuner" and "rejected" in d["proposal"]["note"]


def test_model_memo_with_invented_number_is_rejected(fake_gateway):
    fake_gateway("1. Order 77 hosts today [F1]\n2. x [F2]\n3. y [F3]")
    d = c.post("/api/memo", json={"scenario": "launch", "engine": "llm"}).json()
    assert d["memo"]["source"] == "offline" and "rejected" in d["memo"]["note"]


def test_model_memo_accepted_when_it_copies_findings(fake_gateway):
    from devicefleet import capacity
    fs = capacity.findings("launch", 25)
    fake_gateway("\n".join(f"{f['text']} [{f['id']}]" for f in fs[:3]))
    d = c.post("/api/memo", json={"scenario": "launch", "engine": "llm"}).json()
    assert d["memo"]["source"] == "model" and d["memo"]["valid"] and d["memo"]["tier"] == "fallback"
