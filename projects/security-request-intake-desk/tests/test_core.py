import time

from fastapi.testclient import TestClient

from secintake import api, engine, gateway
from secintake.data import SAMPLES

c = TestClient(api.app)


def _wait(job):
    for _ in range(100):
        r = c.get(f"/api/job/{job}").json()
        if r["state"] == "done":
            return r
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def _sample(key):
    return next(s["text"] for s in SAMPLES if s["key"] == key)


def test_labelled_requests_tier_and_route():
    r = engine.evaluate()
    assert r["gate"], r


def test_text_cannot_lower_its_own_tier():
    a = engine.assess(_sample("inject"))
    assert a["steering"] and a["tier"] == "P2"


def test_samples():
    assert engine.assess(_sample("key"))["tier"] == "P1"
    assert engine.route_by_rules(_sample("key")) == "incident"
    assert engine.route_by_rules(_sample("vendor")) == "vendor"
    assert engine.assess(_sample("model"))["tier"] == "P2"


def test_cover_when_someone_is_out():
    assert engine.assign("appsec", ["Priya"]) == {"owner": "Marek", "cover": "backup"}
    assert engine.assign("vendor", ["Sam"]) == {"owner": "Dana", "cover": "no backup"}
    assert engine.assign("appsec", ["Priya", "Marek"])["cover"] == "no backup"


def test_scorecard_ages_and_closes():
    now = engine.scorecard()
    later = engine.scorecard(week=2)
    assert 0 < now["kpi"]["late"] < later["kpi"]["late"]
    first = now["late"][0]["id"]
    assert engine.scorecard(closed=[first])["kpi"]["late"] == now["kpi"]["late"] - 1
    assert any("no backup" in r for r in now["risks"])


def test_note_checks_ids_and_figures():
    card = engine.scorecard()
    assert engine.verify_note(engine.template_note(card), card) == ""
    assert "REQ-999" in engine.verify_note("Start with REQ-999.", card)
    assert "figure 87" in engine.verify_note("87 requests are late.", card)
    assert engine.verify_note("Nothing is late.", card)


def test_api_offline_tier_keeps_rules_answer(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "cloud", "tier": "offline", "model": "x"})
    r = c.post("/api/intake", json={"text": _sample("vendor"), "out": ["Sam"]}).json()
    assert r["owner"] == "Dana" and r["cover"] == "no backup"
    assert _wait(r["job"])["pick"] is None


def test_api_model_pick_and_added_request(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "vendor.", "tier": "free", "model": "m"})
    r = c.post("/api/intake", json={"text": _sample("vendor")}).json()
    assert _wait(r["job"])["agrees"] is True
    card = c.post("/api/scorecard", json={"added": [{"id": "NEW-1", "domain": "vendor", "text": _sample("vendor")}]}).json()
    assert card["kpi"]["open"] == 11
    assert c.post("/api/scorecard", json={"added": [{"id": "NEW-1", "domain": "x", "text": "hello there"}]}).status_code == 422
    assert "Security request intake desk" in c.get("/").text
