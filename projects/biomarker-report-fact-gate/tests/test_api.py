from fastapi.testclient import TestClient

from biomarkerfacts import api, live

c = TestClient(api.app)


def test_health_and_overview():
    assert c.get("/health").json()["ok"] is True
    o = c.get("/api/overview").json()
    assert o["production"] == "v2-grounded" and o["audit"]["usable"] and len(o["members"]) == 5


def test_promote_blocked_then_allowed():
    c.post("/api/reset")
    r = c.post("/api/promote", json={"writer": "v1-fluent"})
    assert r.status_code == 409 and "ungrounded number" in r.json()["detail"]
    assert c.get("/api/overview").json()["production"] == "v2-grounded"
    assert c.post("/api/promote", json={"writer": "v2-grounded"}).status_code == 200


def test_check_endpoint():
    r = c.post("/api/check", json={"member": "m1", "text": "Your ApoB is 999 mg/dL, above the reference range of 40 to 90 mg/dL."}).json()
    assert not r["pass"] and r["counts"]["ungrounded_number"] == 1


def test_unknown_inputs():
    assert c.post("/api/eval", json={"writer": "nope"}).status_code == 404
    assert c.post("/api/live", json={"member": "zz"}).status_code == 404


def test_live_offline_ships_checked_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = c.post("/api/live", json={"member": "m2"}).json()
    assert r["model_text"] is None and r["shipped_source"] == "checked template" and "offline" in r["source"]


def test_live_blocks_bad_model_text(monkeypatch):
    bad = live.llm.Reply("Your ApoB is 500 mg/dL.", "free", "test model")
    monkeypatch.setattr(live.llm, "chat", lambda *a, **k: bad)
    r = c.post("/api/live", json={"member": "m1"}).json()
    assert r["findings"] and r["shipped_source"].startswith("checked template") and r["shipped"] != bad.text


def test_live_passes_clean_model_text(monkeypatch):
    from biomarkerfacts.data import members
    from biomarkerfacts.writers import write
    good = live.llm.Reply(write("v2-grounded", members()["m3"]["panel"]), "free", "test model")
    monkeypatch.setattr(live.llm, "chat", lambda *a, **k: good)
    r = c.post("/api/live", json={"member": "m3"}).json()
    assert not r["findings"] and r["shipped"] == good.text
