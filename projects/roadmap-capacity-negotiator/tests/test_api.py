import time

import pytest
from fastapi.testclient import TestClient

from rcn import api, gateway

client = TestClient(api.app)


def _wait(job):
    for _ in range(60):
        d = client.get(f"/api/job/{job}").json()
        if d["state"] != "pending":
            return d
        time.sleep(0.05)
    raise AssertionError("job stuck")


@pytest.fixture
def fake_gateway(monkeypatch):
    def make(text, tier="fallback"):
        monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": text, "tier": tier, "label": "t", "model": "m", "ms": 5})
    return make


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "Roadmap capacity negotiator" in client.get("/").text


def test_plan_and_unknown_scenario():
    p = client.post("/api/plan", json={"scenarios": ["borrow_bugs"]}).json()
    assert p["blocked"]
    assert client.post("/api/plan", json={"scenarios": ["nope"]}).status_code == 422


def test_intake_offline_keeps_baseline(fake_gateway):
    fake_gateway("", tier="offline")
    r = client.post("/api/intake", json={"text": "Two prospects need ordering guarantees on the MySQL capture", "arr": 1200}).json()
    assert r["baseline"]["team"] == "connectors" and r["baseline"]["size"] == "L"
    d = _wait(r["job"])
    assert d["ok"] is False and "offline" in d["note"]


def test_intake_model_answer_reflows(fake_gateway):
    fake_gateway("team=connectors; size=L")
    r = client.post("/api/intake", json={"text": "Two prospects need ordering guarantees on the MySQL capture", "arr": 1200}).json()
    d = _wait(r["job"])
    assert d["ok"] and d["model_flow"]["diff"]["bumped"] == ["R3"] and d["agrees"]


def test_intake_bad_model_answer_rejected(fake_gateway):
    fake_gateway("sure, put it on marketing")
    r = client.post("/api/intake", json={"text": "Something about connectors please"}).json()
    assert _wait(r["job"])["ok"] is False


def test_reply_accepts_and_rejects(fake_gateway):
    fake_gateway("Sales, the warehouse merge is deferred to next quarter because Connectors holds 15 weeks for reliability.")
    r = client.post("/api/reply/R4", json={}).json()
    assert _wait(r["job"])["ok"] is True
    fake_gateway("Sales, deferred to next quarter, and it ships in 3 weeks.")
    r = client.post("/api/reply/R4", json={}).json()
    d = _wait(r["job"])
    assert d["ok"] is False and "3" in d["check"]


def test_reply_to_committed_is_409():
    assert client.post("/api/reply/R1", json={}).status_code == 409
    assert client.post("/api/reply/R99", json={}).status_code == 404


def test_board_contradiction_rejected(fake_gateway):
    fake_gateway("Committed 6 requests with a reliability hold on Connectors; no hire in Runtime.")
    r = client.post("/api/board", json={}).json()
    d = _wait(r["job"])
    assert d["ok"] is False and "no hire" in d["check"]


def test_gateway_down_message(monkeypatch):
    monkeypatch.setattr(gateway, "URL", "")
    r = client.post("/api/board", json={}).json()
    assert "Model not used" in _wait(r["job"])["note"]


def test_check_endpoint():
    c = client.get("/api/check").json()
    assert c["selftest_ok"] and all(g["ok"] for g in c["guards"])


def test_gateway_retries_busy_lane(monkeypatch):
    import io
    import json
    import urllib.error

    calls = []

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content": "ok"}}], "x_tier": "fallback"}).encode()

    def fake_open(req, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError("u", 429, "busy", {"Retry-After": "0"}, io.BytesIO(json.dumps({"error": {"retryable": True, "limit": "queue"}}).encode()))
        return Resp()

    monkeypatch.setattr(gateway, "URL", "http://x")
    monkeypatch.setattr(gateway.urllib.request, "urlopen", fake_open)
    assert gateway.chat("s", "p")["text"] == "ok" and len(calls) == 2


def test_gateway_hourly_limit_not_retried(monkeypatch):
    import io
    import json
    import urllib.error

    def fake_open(req, timeout):
        raise urllib.error.HTTPError("u", 429, "limit", {}, io.BytesIO(json.dumps({"error": {"retryable": True, "limit": "hourly"}}).encode()))

    monkeypatch.setattr(gateway, "URL", "http://x")
    monkeypatch.setattr(gateway.urllib.request, "urlopen", fake_open)
    with pytest.raises(RuntimeError, match="rate limit"):
        gateway.chat("s", "p")
