import itertools

from fastapi.testclient import TestClient

from desktop_release import delivery, sim, update
from desktop_release.api import app


def test_safe_order_cuts_off_nobody():
    s = sim.rollout()["summary"]
    assert (s["dropped"], s["refused"], s["version_faults"]) == (0, 0, 0)


def test_ticket_order_is_refused():
    r = sim.rollout(order="ticket")
    assert r["summary"]["dropped"] > 0 and r["summary"]["refused"] > 0
    assert r["summary"]["version_faults"] == 1
    assert r["summary"]["verdict"] == "not safe to run"


def test_safe_order_never_cuts_a_session_at_any_setting():
    for start, hours, parallel, spare in itertools.product(sim.STARTS, (4, 8, 12), (1, 4), (0, 2)):
        r = sim.rollout(start, hours, parallel, spare)
        assert r["summary"]["dropped"] == 0
        assert r["summary"]["hosts_done"] + len(r["deferred"]) == len(sim.HOSTS)
        assert all(sum(v in ("draining", "patching") for v in p["states"].values()) <= parallel for p in r["series"])


def test_delivery_respects_capacity_and_dependencies():
    for p, s, rel in itertools.product((1, 3, 8), (1, 3, 8), (0, 50, 100)):
        d = delivery.plan(p, s, rel)
        ids = {t["id"] for t in d["placed"]}
        assert all(set(t["needs"]) <= ids for t in d["placed"])
        assert all(g["free"] >= 0 for g in d["groups"])
        assert len(d["placed"]) + len(d["slipped"]) == len(delivery.TASKS)


def test_model_wording_with_a_new_number_is_refused():
    lines = update.facts(sim.rollout(), delivery.plan())
    assert "99" in update.check("We expect 99 percent success.", lines)
    assert update.check("The release is planned overnight.", lines) == ""


def test_model_wording_must_say_unsafe():
    lines = update.facts(sim.rollout(order="ticket"), delivery.plan())
    assert update.check("All is well.", lines)
    assert update.check("This plan is not safe to run.", lines) == ""


def test_api_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    assert c.get("/health").json() == {"status": "ok"}
    assert "release planner" in c.get("/").text
    assert "template" in c.post("/api/update", json={}).json()["source"]
    assert c.post("/api/rollout", json={"hours": 99}).status_code == 422


def test_reliability_share_trades_against_features():
    low, high = delivery.plan(reliability=0), delivery.plan(reliability=100)
    assert all(t["kind"] == "feature" for t in low["placed"])
    assert all(t["kind"] == "reliability" for t in high["placed"])
