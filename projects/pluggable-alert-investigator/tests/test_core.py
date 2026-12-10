from fastapi.testclient import TestClient

from alertinv import agent, connectors, narrate
from alertinv.api import Session, app
from alertinv.schema import ingest

client = TestClient(app)


def run(s: Session, alert: str) -> dict:
    return agent.investigate(agent.ALERTS[alert], s.store, set(s.connected), s.notes)


def full() -> Session:
    s = Session()
    for name in ("endpoint", "cloud", "files"):
        s.connect(name)
    return s


def test_every_connector_meets_the_contract():
    found = connectors.discover()
    assert set(found) == {"identity", "endpoint", "cloud", "files"}
    for c in found.values():
        good, bad = ingest(c, c.sample())
        assert good and not bad
        assert {e.source for e in good} == {c.name}


def test_redelivery_is_ignored():
    s = Session()
    assert s.connect("identity")["new"] == 0


def test_changed_format_is_set_aside_with_a_reason():
    for c in connectors.discover().values():
        record = dict(c.sample()[0])
        key = next(iter(record))
        record[key + "_v2"] = record.pop(key)
        good, bad = ingest(c, [record])
        assert not good and "missing" in bad[0]["why"]


def test_more_sources_turn_a_suspicion_into_a_verdict():
    s = Session()
    first = run(s, "ALR-1")
    assert first["verdict"] == "needs analyst" and len(first["gaps"]) == 3
    s.connect("cloud")
    assert run(s, "ALR-1")["verdict"] == "malicious"


def test_analyst_note_carries_to_the_next_alert():
    s = full()
    assert run(s, "ALR-2")["verdict"] == "needs analyst"
    s.notes["198.51.100.7"] = "our company VPN exit"
    assert run(s, "ALR-2")["verdict"] == "benign"
    assert run(s, "ALR-3")["verdict"] == "benign"


def test_a_note_cannot_close_a_real_takeover_or_hide_a_gap():
    s = full()
    s.notes["203.0.113.50"] = "our company VPN exit"
    assert run(s, "ALR-1")["verdict"] == "malicious"
    partial = Session()
    partial.notes["198.51.100.7"] = "our company VPN exit"
    assert run(partial, "ALR-2")["verdict"] == "needs analyst"


def test_model_may_only_reorder(monkeypatch):
    monkeypatch.setattr(agent.gateway, "chat", lambda *a, **k: {"text": "data, delete_everything", "tier": "test"})
    order, _ = agent.plan(agent.ALERTS["ALR-1"], list(agent.QUESTIONS))
    assert order[0] == "data" and sorted(order) == sorted(agent.QUESTIONS)


def test_summary_with_invented_evidence_is_rejected(monkeypatch):
    result = run(full(), "ALR-1")
    monkeypatch.setattr(narrate.gateway, "chat", lambda *a, **k: {"text": "All fine [aud-99].", "tier": "test"})
    out = narrate.summarise(result)
    assert "does not exist" in out["rejected"]["why"]
    assert "aud-99" in narrate.check("Taken over [aud-2, aud-99].", result)


def test_api_walk():
    h = {"x-session": "t1"}
    assert client.get("/health").json()["connectors"] == 4
    assert client.get("/").status_code == 200
    assert client.post("/api/investigate", json={"id": "ALR-1"}, headers=h).json()["verdict"] == "needs analyst"
    client.post("/api/connect", json={"source": "cloud"}, headers=h)
    assert client.post("/api/investigate", json={"id": "ALR-1"}, headers=h).json()["verdict"] == "malicious"
    assert "def parse" in client.get("/api/connector/files").json()["code"]
    again = client.post("/api/redeliver", json={"source": "cloud"}, headers=h).json()
    assert again["new"] == 0 and len(again["quarantined"]) == 1
    assert client.post("/api/connect", json={"source": "nope"}, headers=h).status_code == 404


def test_summary_endpoint_without_a_model_says_code_wrote_it(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = client.post("/api/summary", json={"id": "ALR-1"}, headers={"x-session": "t2"}).json()
    assert out["by"].startswith("code") and "[idp-" in out["text"]
