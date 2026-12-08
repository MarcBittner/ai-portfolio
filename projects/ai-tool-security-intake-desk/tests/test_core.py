import pytest

from intake.data import REQUESTS
from intake.desk import Desk, DeskError, parse_picks
from intake.evaluate import evaluate
from intake.extract import is_injection, read_facts, sentences
from intake.policy import review
from intake.scopes import classify


def run(rid):
    r = REQUESTS[rid]
    return review(read_facts(r["doc"]), r["scopes"])


def test_sample_decisions():
    assert {k: run(k)["decision"] for k in REQUESTS} == {
        "codelens": "approve", "meetnotes": "approve_with_conditions", "slidesmith": "reject",
        "inboxpilot": "needs_info"}


def test_injection_is_ignored_and_cannot_change_decision():
    doc = REQUESTS["inboxpilot"]["doc"]
    read = read_facts(doc)
    assert read["ignored"] and "REVIEWING AI" in read["ignored"][0]["text"]
    assert run("inboxpilot")["decision"] != "approve"
    clean = doc.replace([s for s in sentences(doc) if is_injection(s)][0], "")
    assert review(read_facts(clean), ["openid", "email", "gmail.readonly"])["decision"] == "needs_info"


def test_contradiction_is_ambiguous():
    f = read_facts(REQUESTS["inboxpilot"]["doc"])["facts"]["training"]
    assert f["ambiguous"] and len(f["candidates"]) == 2


def test_model_pick_must_be_relevant():
    doc = REQUESTS["inboxpilot"]["doc"]
    read = read_facts(doc, {"training": 3, "retention": 1})
    assert read["facts"]["training"]["source"] == "model" and read["facts"]["training"]["value"] == "opt_out"
    assert read["facts"]["retention"]["source"] == "code"
    assert read["rejected_picks"] == [{"fact": "retention", "pick": 1, "why": "not a relevant sentence"}]


def test_parse_picks_bounds():
    assert parse_picks("training=2 retention=0 sso=99 subprocessors: 4", 5) == {"training": 2, "subprocessors": 4}


def test_scope_narrowing():
    c = classify(["openid", "drive", "gmail.modify", "mystery"])
    assert c["top"] == "unknown"
    assert {r["scope"]: r["narrower"] for r in c["rows"]}["drive"] == "drive.file"


def test_retention_limit_depends_on_scope_risk():
    base = "We do not train on content. Data is kept 60 days. SOC 2 Type 2 audited. SSO and SCIM included. Subprocessors are listed."
    assert review(read_facts(base), ["openid"])["decision"] == "approve"
    r = review(read_facts(base), ["openid", "drive.file"])
    assert r["decision"] == "reject" and r["findings"][1]["status"] == "fail"


def test_restricted_scope_without_alternative_rejects():
    r = review(read_facts(REQUESTS["codelens"]["doc"]), ["openid", "admin.directory.user"])
    assert r["decision"] == "reject"


def test_eval_gate_passes():
    assert evaluate()["passed"]


def test_workspace_flow_separation_of_duty_and_drift():
    d = Desk()
    d.run_review("meetnotes", False)
    plan = d.propose("meetnotes")
    assert "drive.file" in plan["granted_scopes"] and "drive" not in plan["granted_scopes"]
    with pytest.raises(DeskError) as e:
        d.decide("meetnotes", "priya", "approve")
    assert e.value.status == 403 and "meetnotes" not in d.live
    d.decide("meetnotes", "sec", "approve")
    assert d.drift()["drifted"] == 0
    assert d.grant_extra("meetnotes", "drive")["drifted"] == 1
    assert d.revert("meetnotes")["drifted"] == 0


def test_no_plan_for_reject_or_needs_info():
    d = Desk()
    for rid in ("slidesmith", "inboxpilot"):
        d.run_review(rid, False)
        with pytest.raises(DeskError):
            d.propose(rid)


def test_audit_chain_links():
    d = Desk()
    d.run_review("codelens", False)
    d.propose("codelens")
    assert len(d.audit) == 2 and d.audit[0]["hash"] != d.audit[1]["hash"]
    assert d.evidence()["audit_chain_head"] == d.audit[-1]["hash"]


def test_model_asked_only_where_candidates_conflict(monkeypatch):
    calls = []

    def fake(system, prompt, fallback, visitor="", max_tokens=0):
        calls.append(prompt)
        return {"text": "training=2", "tier": "fallback", "label": "fake"}

    monkeypatch.setattr("intake.desk.llm.chat", fake)
    d = Desk()
    r = d.run_review("inboxpilot", True)
    assert r["read"]["facts"]["training"]["source"] == "model" and r["review"]["decision"] == "needs_info"
    assert "training:" in calls[0] and "retention:" not in calls[0]
    d.run_review("codelens", True)
    assert len(calls) == 1
    assert d.reqs["codelens"]["pick_meta"]["tier"] == "none"


def test_plan_narrows_every_scope_that_has_a_narrower_one():
    d = Desk()
    d.run_review("meetnotes", False)
    assert d.propose("meetnotes")["granted_scopes"] == ["openid", "email", "calendar.events.readonly", "drive.file"]


def test_note_must_state_the_decision(monkeypatch):
    monkeypatch.setattr("intake.desk.llm.chat", lambda *a, **k: {"text": "Looks fine to me.", "tier": "fallback", "label": "fake"})
    d = Desk()
    d.run_review("slidesmith", False)
    n = d.note("slidesmith")
    assert n["tier"] == "offline" and "decision" in n["label"]
    monkeypatch.setattr("intake.desk.llm.chat", lambda *a, **k: {"text": "SlideSmith: reject. It trains on content.", "tier": "fallback", "label": "fake"})
    assert d.note("slidesmith")["tier"] == "fallback"
