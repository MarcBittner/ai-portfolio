import pytest
from fastapi.testclient import TestClient

from msr import api, gateway


@pytest.fixture
def client(monkeypatch):
    api.JOBS.clear()
    return TestClient(api.app)


def _wait(client, job):
    for _ in range(100):
        d = client.get(f"/api/job/{job}").json()
        if d["state"] != "pending":
            return d
    raise AssertionError("job did not finish")


def fake(text, tier="fallback"):
    return lambda system, prompt, visitor="", max_tokens=90: {"text": text, "tier": tier, "label": "test", "model": "m", "ms": 1}


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200


def test_world_reports_violations(client):
    w = client.post("/api/world", json={"scenarios": ["lab2_closed"]}).json()
    assert w["open"] == 3 and w["unmet"] > 0 and len(w["grid"]) == 28


def test_unknown_scenario_and_illegal_move(client):
    assert client.post("/api/world", json={"scenarios": ["nope"]}).status_code == 422
    bad = {"scenarios": ["brooks_pt"], "applied": [{"sec": "S01", "period": 1, "room": "R101", "teacher": "T1"}]}
    assert client.post("/api/world", json=bad).status_code == 422


def test_options_model_pick_validated(client, monkeypatch):
    monkeypatch.setattr(gateway, "URL", "http://x")
    monkeypatch.setattr(gateway, "chat", fake("pick=A"))
    r = client.post("/api/options", json={"scenarios": ["lab2_closed"]}).json()
    assert r["options"] and r["target"]
    d = _wait(client, r["job"])
    assert d["ok"] and d["agrees"] and d["move"]["sec"] == r["target"]
    w = client.post("/api/world", json={"scenarios": ["lab2_closed"], "applied": [d["move"]]}).json()
    assert w["open"] == 2


def test_options_rejects_letter_not_offered(client, monkeypatch):
    monkeypatch.setattr(gateway, "chat", fake("pick=Z"))
    r = client.post("/api/options", json={"scenarios": ["lab2_closed"]}).json()
    d = _wait(client, r["job"])
    assert d["ok"] is False and "not one of the offered" in d["check"]


def test_offline_tier_is_labelled_not_used(client, monkeypatch):
    monkeypatch.setattr(gateway, "chat", fake("pick=A", tier="offline"))
    r = client.post("/api/options", json={"scenarios": ["lab2_closed"]}).json()
    d = _wait(client, r["job"])
    assert d["ok"] is False and d["model"]["tier"] == "offline"


def test_abstain_when_no_substitute(client):
    r = client.post("/api/options", json={"scenarios": ["green_leave"]}).json()
    assert r["options"] == [] and r["job"] is None and "person decides" in r["message"]


def test_notice_checked_against_facts(client, monkeypatch):
    sc = ["lab2_closed"]
    monkeypatch.setattr(gateway, "chat", fake("pick=A"))
    r = client.post("/api/options", json={"scenarios": sc}).json()
    move = _wait(client, r["job"])["move"]
    body = {"scenarios": sc, "applied": [move]}
    monkeypatch.setattr(gateway, "chat", fake("S07 Biology moves to R104 and we guarantee it."))
    n = client.post("/api/notice", json=body).json()
    assert "S07" in n["facts"]
    assert _wait(client, n["job"])["ok"] is False
    assert client.post("/api/notice", json={"scenarios": sc}).status_code == 409


def test_check_endpoint(client):
    c = client.get("/api/check").json()
    assert c["selftest_ok"] and c["eval"]["gate_ok"] and all(g["ok"] for g in c["guards"])
