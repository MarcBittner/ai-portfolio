import pytest
from fastapi.testclient import TestClient

from jobagent import api, engine, llm
from jobagent import evaluate as ev
from jobagent.session import Session, SessionError, fid

SID = "t1"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.store._items.clear()
    return TestClient(api.app)


def sess(case):
    return Session(engine.CASES[case]["state"], case)


def post(c, path, **body):
    return c.post(path, json={"session": SID, **body})


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Diagnosis and plans" in client.get("/").text


@pytest.mark.parametrize("case", list(engine.CASES))
def test_diagnosis_matches_answer_key(case):
    assert {fid(f) for f in sess(case).findings()} == engine.EXPECTED[case]


def test_thresholds_are_exclusive_at_the_edge():
    s = engine.CASES["edge-cases"]["state"]
    assert engine.check(s) == []
    s2 = {**s, "funnel": {**s["funnel"], "sourced": 29}}
    assert [f["rule"] for f in engine.check(s2)] == ["JA-PIPE-001"]
    s3 = {**s, "funnel": {**s["funnel"], "replied": 2}}
    assert [f["rule"] for f in engine.check(s3)] == ["JA-REPLY-001"]
    s4 = {**s, "waiting": [{"candidate": "C-90", "days": 4}]}
    assert [f["rule"] for f in engine.check(s4)] == ["JA-WAIT-001"]


def test_few_contacts_do_not_trigger_reply_rule():
    s = engine.CASES["edge-cases"]["state"]
    s2 = {**s, "funnel": {**s["funnel"], "contacted": 19, "replied": 0}}
    assert engine.check(s2) == []


def test_external_action_needs_approval_and_name():
    s = sess("low-replies")
    pid = fid(s.findings()[0])
    with pytest.raises(SessionError, match="approval required"):
        s.apply(pid)
    with pytest.raises(SessionError, match="name"):
        s.approve(pid, " ")


def test_failed_strategy_is_remembered_and_next_one_is_chosen():
    s = sess("low-replies")
    pid = fid(s.findings()[0])
    assert s.findings()[0]["strategy"] == "personalised-opening"
    s.approve(pid, "Rec")
    assert s.apply(pid)["cleared"] is False
    nxt = s.findings()[0]
    assert nxt["strategy"] == "team-story"
    with pytest.raises(SessionError, match="approval required"):
        s.apply(pid)
    s.approve(pid, "Rec")
    assert s.apply(pid)["cleared"] is True
    assert s.findings() == []


def test_all_strategies_exhausted_blocks_for_a_recruiter():
    st = {**engine.CASES["low-replies"]["state"], "world": {}}
    s = Session(st, "x")
    pid = fid(s.findings()[0])
    for _ in range(3):
        s.approve(pid, "Rec")
        s.apply(pid)
    f = s.findings()[0]
    assert f["blocked"] and f["strategy"] is None
    with pytest.raises(SessionError, match="blocked"):
        s.approve(pid, "Rec")


def test_flaky_tool_retries_with_one_effect():
    s = sess("stalled-scheduling")
    pid = fid(s.findings()[0])
    s.approve(pid, "Rec")
    assert s.apply(pid)["cleared"]
    topics = [e["topic"] for e in s.events]
    assert "tool.error" in topics and "retry" in topics and topics.count("tool.ok") == 1
    assert s.state["funnel"]["interviewed"] == 3 + 9


def test_duplicate_effect_is_suppressed():
    s = sess("thin-pipeline")
    pid = fid(s.findings()[0])
    f = s.findings()[0]
    s.approve(pid, "Rec")
    s.effects.add(f"{pid}|{f['strategy']}")
    before = s.state["funnel"]["sourced"]
    s.apply(pid)
    assert s.state["funnel"]["sourced"] == before
    assert "effect.suppressed" in [e["topic"] for e in s.events]


def test_promotion_gate_and_auto_run():
    s = sess("thin-pipeline")
    pid = fid(s.findings()[0])
    with pytest.raises(SessionError, match="needs 2"):
        s.promote("sourcing")
    for _ in range(2):
        s.approve(pid, "Rec")
        s.apply(pid)
    s.promote("sourcing")
    assert s.levels["sourcing"] == 2


def test_promoted_internal_agent_runs_without_approval_but_external_never_does():
    st = {**engine.CASES["thin-pipeline"]["state"], "world": {"sourcing:adjacent-titles": {"sourced": 1}}}
    s = Session(st, "x")
    s.levels["sourcing"] = 2
    pid = fid(s.findings()[0])
    s.apply(pid)
    assert s.audit[-1]["action"].startswith("auto-run")
    o = sess("low-replies")
    o.levels["outreach"] = 2
    with pytest.raises(SessionError, match="approval required"):
        o.apply(fid(o.findings()[0]))


def test_rejection_blocks_promotion_and_enters_memory_redacted():
    s = sess("thin-pipeline")
    pid = fid(s.findings()[0])
    s.reject(pid, "Rec", "too broad, ask jane.doe@example.com or +1 415 555 0100")
    note = s.state["memory"][-1]["note"]
    assert "@" not in note and "415" not in note and "[email]" in note and "[phone]" in note
    assert s.state["memory"][-1]["result"] == "rejected"
    assert s.findings()[0]["strategy"] == "remote-expand"
    assert s.track["sourcing"]["rejected"] == 1


def test_audit_chain_links_entries():
    s = sess("thin-pipeline")
    pid = fid(s.findings()[0])
    s.approve(pid, "Rec")
    s.apply(pid)
    assert s.audit[1]["hash"] != s.audit[0]["hash"]
    import hashlib
    import json

    e = {k: v for k, v in s.audit[1].items() if k != "hash"}
    assert s.audit[1]["hash"] == hashlib.sha256((s.audit[0]["hash"] + json.dumps(e, sort_keys=True)).encode()).hexdigest()


def test_api_flow_and_bad_input(client):
    r = post(client, "/api/analyze", case="low-replies")
    assert r.status_code == 200
    f = r.json()["findings"][0]
    assert post(client, f"/api/proposals/{f['id']}/apply").status_code == 409
    assert post(client, f"/api/proposals/{f['id']}/approve", approver="Rec").status_code == 200
    assert post(client, f"/api/proposals/{f['id']}/apply").json()["applied"] == f["id"]
    assert post(client, "/api/analyze", state={"search": "x"}).status_code == 422
    assert post(client, "/api/analyze", case="nope").status_code == 404
    assert client.get("/api/state", params={"session": "unknown"}).status_code == 404
    assert post(client, "/api/agents/outreach/promote").status_code == 409


def test_pasted_state_is_validated(client):
    st = engine.CASES["healthy"]["state"]
    bad = {**st, "funnel": {**st["funnel"], "replied": 99}}
    assert post(client, "/api/analyze", state=bad).status_code == 422
    assert post(client, "/api/analyze", state=st).json()["findings"] == []


def test_llm_template_without_gateway_and_grounding(client):
    out = llm.explain("T", "R-1", {"a": 1}, "fix", "m")
    assert out.tier == "offline" and "R-1" in out.text
    assert llm.grounded("a is 1", "a=1") and not llm.grounded("a is 7", "a=1")
    r = post(client, "/api/analyze", case="low-replies").json()
    e = post(client, "/api/explain", id=r["findings"][0]["id"]).json()
    assert e["tier"] == "offline"


def test_eval_passes_and_fails_when_a_rule_is_broken(monkeypatch):
    assert ev.run()["pass"]
    real = engine.check
    monkeypatch.setattr(engine, "check", lambda s: [f for f in real(s) if f["rule"] != "JA-WAIT-001"])
    assert not ev.run()["pass"]
