import json

import pytest

from peopleops import agents, evalm, store
from gw import make_gateway


def test_v2_beats_v1_on_real_decisions():
    c = evalm.compare("screen-v1", "screen-v2")
    assert c["gate"] is True and c["candidate"]["auc"] > c["current"]["auc"]


def test_gate_blocks_a_worse_version():
    c = evalm.compare("screen-v2", "screen-v1")
    assert c["gate"] is False and "keep screen-v2" in c["verdict"]


def test_keyword_heavy_cv_is_flagged_not_advanced():
    r = agents.screen("c06", "screen-v2")
    assert not r["advance"] and any("validate" in f for f in r["flags"])
    assert agents.screen("c06", "screen-v1")["advance"]


def test_time_off_approves_with_named_cover():
    r = agents.time_off("e02", "2026-12-21", "2026-12-23")
    assert r["decision"] == "approve" and "Maya Reyes" in r["coverage"]["2026-12-21"]
    assert store.outbox[-1]["stage"] == "time_off"


def test_time_off_escalates_when_no_experienced_cover():
    r = agents.time_off("e04", "2026-12-22", "2026-12-24")
    assert r["decision"] == "escalate" and r["gap_days"] == ["2026-12-22", "2026-12-23", "2026-12-24"]
    assert "human" in store.outbox[-1]["subject"]


def test_time_off_new_hire_does_not_count_as_cover():
    assert agents.time_off("e08", "2026-12-30", "2026-12-31")["decision"] == "escalate"


def test_time_off_bad_dates():
    with pytest.raises(ValueError):
        agents.time_off("e01", "2026-12-24", "2026-12-22")


def test_onboarding_sends_only_what_is_due_once():
    first = agents.onboarding_reminders("e07")
    assert {m["subject"].split(" (")[0] for m in first["sent"]} >= {"Reminder: academy enrol", "Reminder: pulse survey"}
    assert agents.onboarding_reminders("e07")["sent"] == []


def test_record_issues_kinds():
    kinds = {(i["employee"], i["kind"]) for i in agents.record_issues()}
    assert {("e03", "outdated"), ("e08", "outdated"), ("e04", "incomplete"), ("e07", "mismatch"), ("e03", "incomplete")} <= kinds


def test_offer_accepted_is_idempotent():
    a = agents.offer_accepted("evt-1", "c01")
    assert not a["duplicate"] and len(a["steps"]) == 5
    n = len(store.employees)
    assert agents.offer_accepted("evt-1", "c01")["duplicate"] and len(store.employees) == n
    with pytest.raises(ValueError):
        agents.offer_accepted("evt-2", "c03")


@pytest.mark.parametrize("raw", ["no json", '{"score": 140, "skills_seen": []}', '{"score": 80, "skills_seen": ["cobol"]}', '{"score": "8", "skills_seen": []}', '{"score": 5, "skills_seen": "python"}'])
def test_structured_output_rejected(raw):
    with pytest.raises(ValueError):
        agents.validate_model_screen(agents.CAND["c01"], raw)


def test_model_answer_used_and_labelled(monkeypatch):
    srv = make_gateway(json.dumps({"score": 82, "skills_seen": ["python", "sql"], "reason": "fits"}))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = agents.screen_with_model("c01")
    assert r["model"]["used"] and r["model"]["tier"] == "fallback" and r["model"]["gap_to_rules"] == 82 - r["score"]


def test_model_inventing_a_skill_falls_back(monkeypatch):
    srv = make_gateway(json.dumps({"score": 99, "skills_seen": ["rust"], "reason": "x"}))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = agents.screen_with_model("c01")
    assert r["model"]["used"] is False and "rust" in r["model"]["note"]


def test_offline_tier_is_not_an_answer(monkeypatch):
    srv = make_gateway("{}", tier="offline")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    assert agents.screen_with_model("c01")["model"]["used"] is False
