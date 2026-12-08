import re

import pytest
from fastapi.testclient import TestClient

from procloop import bpmn, evals, improve, ir, llm
from procloop.api import app
from procloop.scenarios import SCENARIOS
from procloop.sim import mine, simulate, truth_fn


def parsed(key):
    return ir.parse(SCENARIOS[key]["text"])


def test_parser_kinds_match_labels():
    for key, sc in SCENARIOS.items():
        _, steps = parsed(key)
        assert [s.kind for s in steps] == sc["gold"], key


def test_parser_builds_gateways_with_default_branch():
    proc, _ = parsed("claims")
    assert ir.counts(proc) == {"tasks": 8, "gateways": 2}
    xml = bpmn.to_xml(proc, "claims")
    assert xml.count("<bpmn:exclusiveGateway") == 4
    assert re.search(r'exclusiveGateway id="G1"[^>]* default="Flow_\d+"', xml)
    assert "= amount &gt; 5000" in xml


def test_generated_bpmn_passes_lint_for_all_samples():
    for key in SCENARIOS:
        proc, _ = parsed(key)
        assert all(r["ok"] for r in bpmn.lint(bpmn.to_xml(proc, key))), key


def test_lint_catches_dead_end_and_missing_default():
    proc, _ = parsed("claims")
    xml = bpmn.to_xml(proc, "claims")
    broken = re.sub(r' default="Flow_\d+"', "", xml, count=1)
    assert not next(r for r in bpmn.lint(broken) if "conditions" in r["check"])["ok"]
    dangling = re.sub(r'targetRef="N\d+"', 'targetRef="Nmissing"', xml, count=1)
    assert not next(r for r in bpmn.lint(dangling) if "existing" in r["check"])["ok"]


def test_unparseable_xml_is_reported():
    assert bpmn.lint("<nope")[0]["ok"] is False


def test_mining_recovers_planted_problems_and_nothing_on_control():
    for key, sc in SCENARIOS.items():
        proc, _ = parsed(key)
        _, _, props, _, _, _ = improve.full_loop(proc, sc["truth"])
        got = {(p["kind"], p["task"].lower()) for p in props}
        for want in sc["planted"]:
            kind, kw = want.split(":")
            assert any(k == kind and kw in t for k, t in got), (key, want)
        if not sc["planted"]:
            assert props == []


def test_auto_approve_limit_comes_from_the_log_not_the_rules():
    proc, _ = parsed("claims")
    events = simulate(proc, truth_fn(SCENARIOS["claims"]["truth"]), {"severity": 0.3}, 4242, truth_mode=True)
    m = mine(events)
    manager = next(t for n, t in m["tasks"].items() if n.startswith("Manager"))
    assert manager["approve_rate"] < 0.97 and 5000 <= manager["safe_up_to"] <= 15000


def test_apply_keeps_bpmn_valid_and_replay_improves():
    proc, _ = parsed("claims")
    _, _, props, before, after, new = improve.full_loop(proc, SCENARIOS["claims"]["truth"])
    assert after["mean_cycle_min"] < before["mean_cycle_min"] * 0.85
    assert all(r["ok"] for r in bpmn.lint(bpmn.to_xml(new, "x")))
    assert "timerEventDefinition" in bpmn.to_xml(new, "x")
    assert improve.gain(before, after)["mean_cycle_pct"] > 15


def test_rejected_proposal_changes_nothing():
    proc, _ = parsed("claims")
    assert improve.apply(proc, {"kind": "escalation", "task_id": "T6", "minutes": 30}) != proc
    assert proc["blocks"][4]["t"] == "task" and "esc" not in proc["blocks"][4]


def test_eval_gate_passes_and_fails_when_parser_is_broken():
    assert evals.run()["passed"] is True
    bad = evals.run(degrade=True)
    assert bad["passed"] is False
    assert not next(c for c in bad["checks"] if c["check"].startswith("every step kind"))["ok"]


def test_classify_steps_validates_model_lines(monkeypatch):
    text = "1. a thing|agent|Classify a thing\nnonsense\n2|robot|x\n3|user|Wrong words"
    reply = llm.Reply(text, "fallback", "q", "small")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: reply)
    out, _ = llm.classify_steps(["a classified thing", "b", "c"])
    assert out == {0: ("agent", "Classify a thing"), 2: ("user", None)}


@pytest.fixture
def client():
    return TestClient(app)


def test_health_and_page(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "Process to BPMN" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200


def test_full_flow_with_unavailable_model_is_labelled(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    sid = "test-session-1"
    g = client.post("/api/generate", json={"sid": sid, "scenario": "claims", "use_model": True}).json()
    assert g["has_log"] and "unavailable" in g["labels"]["parser"] and all(x["ok"] for x in g["lint"])
    e = client.post("/api/explain", json={"sid": sid}).json()
    assert e["source"].startswith("template")
    m = client.post("/api/mine", json={"sid": sid}).json()
    ids = [p["id"] for p in m["proposals"]]
    assert len(ids) == 3
    r = client.post("/api/decide", json={"sid": sid, "proposal": ids[0], "decision": "approve"}).json()
    assert r["gain"]["mean_cycle_pct"] > 0
    assert client.post("/api/decide", json={"sid": sid, "proposal": ids[0], "decision": "approve"}).status_code == 409
    r = client.post("/api/decide", json={"sid": sid, "proposal": ids[1], "decision": "reject"}).json()
    assert [a["event"] for a in r["audit"]][-2:] == ["approved", "rejected"]
    assert client.get(f"/api/bpmn?sid={sid}").text.startswith("<?xml")
    n = client.post("/api/narrate", json={"sid": sid}).json()
    assert len(n["items"]) == 3


def test_custom_text_has_no_log_and_edit_of_sample_drops_log(client):
    text = "Clerk files the form.\nThe system archives the form automatically."
    g = client.post("/api/generate", json={"sid": "test-session-2", "text": text}).json()
    assert g["has_log"] is False
    assert client.post("/api/mine", json={"sid": "test-session-2"}).status_code == 409
    assert client.post("/api/generate", json={"sid": "test-session-3", "text": "hi"}).status_code == 422


def test_model_wording_with_invented_numbers_is_rejected(client, monkeypatch):
    from procloop import api

    monkeypatch.setattr(api.llm, "narrate", lambda *a, **k: llm.Reply("It saves 99 minutes.", "free", "m", ""))
    client.post("/api/generate", json={"sid": "test-session-4", "scenario": "claims"})
    client.post("/api/mine", json={"sid": "test-session-4"})
    items = client.post("/api/narrate", json={"sid": "test-session-4"}).json()["items"]
    assert items and all(i["source"].startswith("template (model wording rejected") for i in items)
    assert api.grounded("8 steps", "The process has 8 steps")
