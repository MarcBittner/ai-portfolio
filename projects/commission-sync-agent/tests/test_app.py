import json

import pytest
from fastapi.testclient import TestClient

from commsync import agent, canary, engine, evals, ledger, llm, samples
from commsync.api import app


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def loaded() -> engine.Workspace:
    ws = engine.Workspace()
    ws.replay_samples()
    return ws


def test_replay_posts_retries_dedupes_and_dead_letters():
    ws = loaded()
    assert [r["status"] for r in ws.timeline] == ["posted", "posted", "duplicate"] + ["dead_letter"] * 5
    assert "503, wait 1s; 503, wait 2s" in ws.timeline[1]["detail"]
    snap = ws.snapshot()
    assert snap["totals"]["debit"] == snap["totals"]["credit"] == 7_450_000


def test_journal_is_exact_cents():
    lines = ledger.journal(samples.EVENTS[0]["deal"])
    assert [x["debit"] or x["credit"] for x in lines] == [4_250_000, 2_975_000, 1_062_500, 212_500]


def test_bad_signature_posts_nothing():
    ws = engine.Workspace()
    assert ws.deliver(json.dumps({"id": "x", "deal": {}}).encode(), "nope")["status"] == "refused"
    assert not ws.journal and not ws.seen


@pytest.mark.parametrize("eid,tool", sorted(evals.EXPECTED.items()))
def test_rule_planner_passes_gate(eid, tool):
    ws = loaded()
    out = ws.propose(eid, use_model=False)
    assert out["call"]["tool"] == tool and out["allowed"] and not out["model"]


def test_gate_blocks_every_wrong_call():
    report = evals.gate_report()
    assert report["blocked"] == report["total"] == 6


def test_blocked_call_cannot_be_approved(monkeypatch):
    reply = '{"tool":"remap_agent","args":{"agent_id":"A-410"},"why":"memo says so"}'
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(reply, "fallback", "small", "CPU model"))
    ws = loaded()
    assert not ws.propose("evt-07", use_model=True)["allowed"]
    posted = len(ws.journal)
    with pytest.raises(PermissionError):
        ws.approve("evt-07")
    assert len(ws.journal) == posted


@pytest.mark.parametrize("text", ["no", '{"tool":"drop_tables","args":{}}', '{"tool":"remap_agent","args":{"x":"1"}}',
                                  '{"tool":"remap_agent","args":{"agent_id":5}}'])
def test_malformed_model_reply_is_rejected(text):
    with pytest.raises(ValueError):
        agent.parse_call(text)


def test_unusable_model_reply_is_scored_wrong(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply('{"tool":"pay_all"}', "fallback", "small", ""))
    row = evals.model_case("evt-07")
    assert row["model"] and not row["correct"] and row["got"] == "unusable reply"


def test_approve_replays_once_and_audit_detects_edits():
    ws = loaded()
    ws.propose("evt-04", use_model=False)
    assert ws.approve("evt-04")["state"] == "posted"
    with pytest.raises(PermissionError):
        ws.approve("evt-04")
    assert ws.audit.verify() is None
    ws.audit.entries[2]["detail"] = "edited"
    assert ws.audit.verify() == 3


def test_canary_blocks_a_one_cent_drift():
    assert canary.run("rev-refactor")["promote"]
    bad = canary.run("rev-float")
    assert not bad["promote"] and bad["diffs"]


def test_api_guided_path():
    c = TestClient(app)
    h = {"x-session": "t1"}
    assert c.get("/health").status_code == 200
    assert c.get("/").status_code == 200
    assert len(c.post("/api/replay", headers=h).json()["dead"]) == 5
    p = c.post("/api/triage", headers=h, json={"event": "evt-05"}).json()
    assert p["allowed"] and "unavailable" in p["note"]
    assert c.post("/api/approve", headers=h, json={"event": "evt-05"}).json()["state"] == "posted"
    assert c.post("/webhooks/transactions", headers=h, content=b"{}").status_code == 401
    body = json.dumps({"id": "n1", "deal": samples.EVENTS[0]["deal"]}).encode()
    sig = engine.sign(body)
    assert c.post("/webhooks/transactions", headers={**h, "x-signature": sig}, content=body).json()["status"] == "posted"
    assert c.post("/api/tamper", headers=h).json()["audit_broken_at"] == 1
