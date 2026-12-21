import json

from pas_engine import llm
from pas_engine.engines import (
    SyncLetterEngine,
    TriageEngine,
    check_narrative,
    default_narrative,
    parse_narrative,
    redact_for_model,
)
from pas_engine.obs import Metrics
from pas_engine.pas import parse_claim_response, sample_response


def decision(scenario="approved"):
    return parse_claim_response(sample_response(scenario))["decision"]


def test_redaction_removes_patient_identifiers():
    d = decision("approved")
    red = redact_for_model(d)
    assert set(red) == {"status", "service", "reason"}
    blob = json.dumps(red)
    for secret in (d["patient"]["member_id"], d["patient"]["name"], d["request_id"], d["auth_reference"]):
        assert secret not in blob


def test_offline_letter_renders_facts_and_is_not_model_written():
    m = Metrics()
    out = SyncLetterEngine(m).generate(decision("approved"))
    assert out["path"] == "template-unavailable"
    assert not out["model_used"]
    assert "APPROVED" in out["letter"]["body"]
    assert "NW-88213-04" in out["letter"]["body"]
    assert "PA-2026-000418" in out["letter"]["body"]
    assert "AUTH-NW-77412" in out["letter"]["body"]
    assert out["guardrail"]["pass"]
    assert m.requests[-1]["path"] == "template-unavailable"


def test_denied_letter_mentions_appeal_rights():
    out = SyncLetterEngine(Metrics()).generate(decision("denied"), record_metrics=False)
    assert "DENIED" in out["letter"]["body"]
    assert "appeal" in out["letter"]["body"].lower()
    assert "not issued" in out["letter"]["body"]


def test_parse_narrative_requires_shape():
    good, problems = parse_narrative('{"summary": "The plan approved it.", "next_steps": ["Keep the letter."]}')
    assert good and not problems
    fenced, _ = parse_narrative('```json\n{"summary": "ok summary here", "next_steps": ["one step"]}\n```')
    assert fenced is not None
    for bad in ("not json at all", '{"summary": "x"}', '{"summary": "", "next_steps": []}',
                '{"summary": "a b c", "next_steps": "not a list"}'):
        assert parse_narrative(bad)[0] is None


def test_guardrail_rejects_promises_identifiers_and_contradictions():
    denied = decision("denied")
    assert check_narrative({"summary": "This is guaranteed approved.", "next_steps": ["Wait."]}, denied)
    assert check_narrative({"summary": "Reference 123456 was created.", "next_steps": ["Wait."]}, denied)
    assert check_narrative({"summary": "The request was approved.", "next_steps": ["Schedule it."]}, denied)
    assert check_narrative({"summary": "The request is pended for now.", "next_steps": ["Call the plan."]}, denied)
    approved = decision("approved")
    assert check_narrative({"summary": "The request was denied.", "next_steps": ["Appeal."]}, approved)
    assert not check_narrative({"summary": "The plan approved this request.", "next_steps": ["Keep the letter."]}, approved)


def test_model_answer_is_used_when_it_passes_the_guardrail(monkeypatch):
    reply = json.dumps({"summary": "The plan approved this request after review.",
                        "next_steps": ["Keep the authorization letter with the chart."]})
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": reply, "tier": "free", "label": "free hosted model"})
    m = Metrics()
    out = SyncLetterEngine(m).generate(decision("approved"))
    assert out["path"] == "model"
    assert out["model_used"] and out["llm"]["tier"] == "free"
    assert out["narrative"]["summary"].startswith("The plan approved")
    assert "Keep the authorization letter" in out["letter"]["body"]
    assert m.requests[-1]["path"] == "model"


def test_model_reply_that_fails_guardrail_is_replaced(monkeypatch):
    reply = json.dumps({"summary": "The request was approved and is guaranteed.", "next_steps": ["Schedule it."]})
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": reply, "tier": "free", "label": "free hosted model"})
    m = Metrics()
    out = SyncLetterEngine(m).generate(decision("denied"))
    assert out["path"] == "template-guardrail"
    assert not out["guardrail"]["pass"] and out["guardrail"]["problems"]
    assert not out["model_used"]
    assert "DECISION: DENIED" in out["letter"]["body"]
    assert m.requests[-1]["guardrail_rejected"]


def test_model_prompt_contains_no_phi(monkeypatch):
    captured = {}

    def fake_chat(system, prompt, **kw):
        captured["prompt"] = prompt
        return {"text": '{"summary": "The plan approved this request.", "next_steps": ["Keep the notice."]}',
                "tier": "free", "label": "free hosted model"}

    monkeypatch.setattr(llm, "chat", fake_chat)
    SyncLetterEngine(Metrics()).generate(decision("approved"), record_metrics=False)
    d = decision("approved")
    for secret in (d["patient"]["member_id"], d["patient"]["name"], d["request_id"], d["auth_reference"], d["service"]["code"]):
        assert secret not in captured["prompt"]


def test_slow_model_hits_the_deadline_and_returns_template(monkeypatch):
    def never_called(*a, **k):
        raise AssertionError("model should not be called past the deadline")

    monkeypatch.setattr(llm, "chat", never_called)
    m = Metrics()
    out = SyncLetterEngine(m).generate(decision("approved"), deadline_ms=1200, simulate_slow_ms=3000)
    assert out["path"] == "template-deadline"
    assert out["latency_ms"] < 1200
    assert out["deadline_ms"] == 1200
    assert not out["model_used"]
    span_names = [s["name"] for s in out["spans"]]
    for expected in ("engine.sync.request", "phi.redact", "llm.generate", "guardrail.structured_output", "letter.render"):
        assert expected in span_names
    llm_span = next(s for s in out["spans"] if s["name"] == "llm.generate")
    assert llm_span["status"] == "deadline"
    assert m.requests[-1]["path"] == "template-deadline"


def test_default_narrative_covers_all_statuses():
    for scenario in ("approved", "partial", "denied", "pended"):
        n = default_narrative(decision(scenario))
        assert n["summary"] and 1 <= len(n["next_steps"]) <= 3


def test_triage_engine_queues_and_drains():
    t = TriageEngine()
    enq = t.enqueue(decision("approved"))
    assert enq["queued"] and enq["queue_depth"] == 1
    assert enq["mode"] == "async" and enq["response"] is None
    drained = t.drain()
    assert drained["queue_depth"] == 0
    row = drained["processed"][0]
    assert row["queue"] == "expedited-review"  # the sample request is urgent
    assert row["turnaround_hours"] == 24
    assert "notify scheduling" in row["action"]
    pended = t.enqueue(decision("pended"))
    assert pended["message_id"].startswith("triage-")
    assert t.drain()["processed"][0]["queue"] == "expedited-review"


def test_metrics_summary_raises_alerts():
    m = Metrics()
    for path in ("model", "template-deadline", "template-deadline", "template-guardrail"):
        m.record(path=path, latency_ms=900, guardrail_rejected=(path == "template-guardrail"), tier="free")
    s = m.summary(deadline_ms=1200, max_fallback_rate=0.25, max_guardrail_rejects=0)
    assert s["requests"] == 4
    assert s["model_answers"] == 1 and s["deterministic_answers"] == 3
    assert s["template_rate"] == 0.75
    assert s["p50_ms"] == 900 and s["p95_ms"] == 900
    alerts = " ".join(s["alerts"])
    assert "deterministic-path rate" in alerts
    assert "rejected by the guardrail" in alerts
    clean = Metrics().summary(deadline_ms=1200, max_fallback_rate=0.25, max_guardrail_rejects=0)
    assert clean["requests"] == 0 and clean["alerts"] == []
