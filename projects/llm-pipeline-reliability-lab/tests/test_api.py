from fastapi.testclient import TestClient

from plrl.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json() == {"ok": True}
    assert "LLM pipeline reliability lab" in c.get("/").text


def test_run_returns_ticket_and_trace():
    r = c.post("/api/run", json={"text": "ana.ruiz@acme.test my laptop battery barely lasts an hour", "prompt_version": "v2"}).json()
    assert r["ok"] and r["ticket"]["category"] == "hardware" and r["spans"]


def test_custom_config_clamps_retries_and_rejects_unknown_prompt():
    r = c.post("/api/eval", json={"prompt_version": "v2", "config": {"retries": 99}}).json()
    assert r["config"]["retries"] == 3
    assert c.post("/api/eval", json={"prompt_version": "nope"}).status_code == 422


def test_gate_endpoint():
    base = {"prompt_version": "v1"}
    assert c.post("/api/gate", json={"baseline": base, "candidate": {"prompt_version": "v2"}}).json()["gate"]["passed"]
    assert not c.post("/api/gate", json={"baseline": base, "candidate": {"prompt_version": "v3"}}).json()["gate"]["passed"]


def test_edited_prompt_changes_the_result():
    text = "access: password\nhardware: laptop"
    r = c.post("/api/run", json={"text": "ana.ruiz@acme.test laptop password", "prompt_text": text}).json()
    assert r["prompt"] == "edited prompt"


def test_live_without_gateway_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert c.post("/api/live", json={"text": "hi"}).json() == {"served": False, "label": "no gateway configured"}
