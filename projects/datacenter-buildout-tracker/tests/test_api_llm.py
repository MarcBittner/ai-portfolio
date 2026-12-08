import json

import pytest
from fastapi.testclient import TestClient

from buildout import api, brief, feed, llm
from buildout.planner import State


@pytest.fixture
def client():
    api._sessions.clear()
    return TestClient(api.app)


def H(sid="t"):
    return {"x-session": sid}


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_state_preloaded(client):
    d = client.get("/api/state", headers=H()).json()
    assert [s["id"] for s in d["sites"]] == ["fra1", "sin1", "iad2"]
    assert d["sites"][0]["slack_days"] == -6
    assert len(d["findings"]) == 5


def test_flow_approve_apply_and_audit(client):
    client.post("/api/analyze", headers=H())
    assert client.post("/api/changes/C2/apply", headers=H()).status_code == 409
    assert client.post("/api/changes/C2/approve", headers=H()).status_code == 200
    d = client.post("/api/changes/C2/apply", headers=H()).json()
    assert "power-n1" not in {f["id"] for f in d["findings"]}
    assert len(d["audit"]) == 3


def test_oversized_proposal_blocked(client):
    ids = [p["id"] for s in client.get("/api/state", headers=H()).json()["sites"]
           for p in s["pos"] if not p["delivered"]]
    d = client.post("/api/propose", json={"pos": ids}, headers=H()).json()
    ch = d["changes"][0]
    assert ch["blast"]["ok"] is False
    assert client.post(f"/api/changes/{ch['id']}/approve", headers=H()).status_code == 409


def test_sessions_are_isolated(client):
    client.post("/api/analyze", headers=H("a"))
    assert client.get("/api/state", headers=H("b")).json()["changes"] == []


def test_unknown_change_404(client):
    assert client.post("/api/changes/C9/approve", headers=H()).status_code == 404


def test_eval_endpoint(client):
    d = client.get("/api/eval").json()
    assert d["problems"] == []


def fake_llm(monkeypatch, text, tier="fallback"):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content": text}}], "x_tier": tier,
                               "x_label": "free hosted model", "model": "m"}).encode()

    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: R())


def test_feed_without_gateway_uses_rules(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = client.post("/api/feed", headers=H()).json()
    assert d["source"]["kind"] == "rules"
    assert d["messages"][0]["slip_days"] == 36


def test_feed_uses_valid_llm_labels(client, monkeypatch):
    labels = "\n".join(f"{m.id}: {m.key}" for m in feed.FEED)
    fake_llm(monkeypatch, labels)
    d = client.post("/api/feed", headers=H()).json()
    assert d["source"]["kind"] == "llm"
    m9 = d["messages"][8]
    assert m9["label"] == "delay" and m9["rules"] == "info"
    assert "needs a person" in m9["note"]


def test_feed_rejects_bad_llm_answer(client, monkeypatch):
    fake_llm(monkeypatch, "I think message 1 is late.")
    d = client.post("/api/feed", headers=H()).json()
    assert d["source"]["kind"] == "rules" and "not one valid label" in d["source"]["label"]


def test_feed_offline_tier_is_not_an_answer(client, monkeypatch):
    fake_llm(monkeypatch, "\n".join(f"{m.id}: ok" for m in feed.FEED), tier="offline")
    assert client.post("/api/feed", headers=H()).json()["source"]["kind"] == "rules"


def test_brief_grounding():
    st = State.fresh()
    p = brief.prompt_text(brief.facts(st))
    good = "fra1 is 6 days late, so re-source the optics order to the second vendor now."
    assert brief.grounded(good, p, ["fra1", "sin1", "iad2"])[0] is True
    assert brief.grounded("fra1 is 77 days late and needs more work now.", p,
                          ["fra1", "sin1", "iad2"])[0] is False
    assert brief.grounded("sea1 is 6 days late and needs more work today.", p,
                          ["fra1", "sin1", "iad2"])[0] is False
    assert brief.grounded("Everything is on schedule and nothing needs attention here.", p,
                          ["fra1"])[0] is False


def test_brief_uses_grounded_llm_text(client, monkeypatch):
    text = ("fra1 is 6 days late and sin1 has 29 days of slack. Six slack numbers hold.\n"
            "- Re-source the optics order.\n- Hold one sin1 rack.\n- Order the carrier.")
    fake_llm(monkeypatch, text)
    d = client.post("/api/brief", headers=H()).json()
    assert d["source"]["kind"] == "llm" and d["prose"] == text
    assert all(r["slack_days"] >= 0 for r in d["after"])


def test_brief_rejects_ungrounded_llm_text(client, monkeypatch):
    fake_llm(monkeypatch, "fra1 is 77 days late, so move everything to sea1 immediately.")
    d = client.post("/api/brief", headers=H()).json()
    assert d["source"]["kind"] == "deterministic" and "rejected" in d["source"]["label"]


def test_gateway_429_is_labelled_not_hidden(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def boom(*a, **k):
        raise llm.urllib.error.HTTPError("http://gw", 429, "slow down", {}, None)

    monkeypatch.setattr(llm.urllib.request, "urlopen", boom)
    for path in ("/api/feed", "/api/brief"):
        d = client.post(path, headers=H()).json()
        assert d["source"]["tier"] == "limit" and "quota reached" in d["source"]["label"]


def test_brief_must_name_the_late_site():
    p = brief.prompt_text(brief.facts(State.fresh()))
    vague = "All sites are closer to their deadlines and the power limits hold. Next: follow up."
    assert brief.grounded(vague, p, ["fra1", "sin1", "iad2"], ("fra1",))[0] is False
