import pytest
from fastapi.testclient import TestClient

from releng import llm, note
from releng.api import app
from releng.data import load
from releng.planner import Session

client = TestClient(app)


def h(sid):
    return {"x-session": sid}


def test_apply_requires_approval():
    s = Session()
    s.analyze()
    with pytest.raises(PermissionError, match="approval is required"):
        s.apply("C1")


def test_propose_rejects_unknown_and_noop():
    s = Session()
    with pytest.raises(ValueError, match="unknown package"):
        s.propose(["not-a-package"])
    with pytest.raises(ValueError, match="newest version"):
        s.propose(["h11-lite"])


def test_api_flow_and_session_isolation():
    r = client.post("/api/analyze", headers=h("a")).json()
    assert len(r["changes"]) == 5
    assert r["summary"]["worst_cvss"] == 9.1 and r["summary"]["vulnerable"] == 2
    assert client.post("/api/changes/C1/apply", headers=h("a")).status_code == 409
    assert client.post("/api/changes/C1/approve", headers=h("a")).status_code == 200
    done = client.post("/api/changes/C1/apply", headers=h("a")).json()
    assert "tlskit" not in {f["pkg"] for f in done["findings"]}
    assert len(client.get("/api/state", headers=h("b")).json()["findings"]) == 5
    assert [a["action"] for a in done["audit"]][-2:] == ["approve", "apply (simulated)"]


def test_api_upgrade_everything_blocked():
    client.post("/api/analyze", headers=h("c"))
    names = [p["name"] for p in client.get("/api/state", headers=h("c")).json()["packages"]]
    r = client.post("/api/propose", json={"packages": names}, headers=h("c")).json()
    ch = r["changes"][-1]
    assert ch["blast"]["ok"] is False and ch["blocked"]
    assert client.post(f"/api/changes/{ch['id']}/approve", headers=h("c")).status_code == 409


def test_unknown_change_404_health_inputs_eval():
    assert client.post("/api/changes/Z9/approve", headers=h("d")).status_code == 404
    assert client.get("/health").json()["status"] == "ok"
    assert set(client.get("/api/inputs").json()) == {"manifest", "sbom", "lock"}
    e = client.get("/api/eval").json()
    assert e["problems"] == [] and e["result"]["finding_recall"] == 1.0
    assert client.get("/").status_code == 200


def test_grounding_rejects_invented_numbers_and_packages():
    env = load()
    prompt = note.prompt_text(note.facts(env))
    assert note.grounded(note.offline_text(note.facts(env)), prompt, env)[0]
    assert not note.grounded("This removes 4242 findings across the whole closure fast.",
                             prompt, env)[0]
    assert not note.grounded("Upgrade tlskit-ng now, the rest of the closure is fine for it.",
                             prompt, env)[0]
    assert not note.grounded("There is no risk here at all for anyone in the closure today.",
                             prompt, env)[0]


def test_grounding_accepts_same_number_written_differently():
    env = load()
    prompt = "largest change disturbs 50.0% of the 14-package closure"
    ok, _ = note.grounded("The widest change disturbs 50% of the closure, so review it alone.",
                          prompt, env)
    assert ok


def test_note_offline_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = note.draft(load())
    assert d["source"]["kind"] == "deterministic" and len(d["plan"]) == 5
    assert (d["before"], d["after"]) == (5, 0)


def test_note_uses_grounded_model_text(monkeypatch):
    env = load()
    good = note.offline_text(note.facts(env))
    def reply(text, tier):
        return lambda *a, **k: llm.Completion(text, tier, tier + " model", "m")

    monkeypatch.setattr(llm, "complete", reply(good, "free"))
    assert note.draft(env)["source"]["kind"] == "llm"
    bad = "Fixes 4242 findings.\n- a risk that is long enough to pass the length check ok"
    monkeypatch.setattr(llm, "complete", reply(bad, "fallback"))
    d = note.draft(env)
    assert d["source"]["kind"] == "deterministic" and "rejected" in d["source"]["label"]


def test_note_after_everything_applied(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    s = Session()
    s.analyze()
    for c in list(s.changes):
        s.approve(c)
        s.apply(c)
    assert note.draft(s.env)["plan"] == []
