from timeentry import describe as desc
from timeentry import llm
from timeentry.data import Event, generate_day
from timeentry.evaluate import evaluate, gate
from timeentry.pipeline import attribute, attribute_event, group, round_up, run


def ev(i, start, dur, src, title, detail, gold=None):
    return Event(f"e{i}", start, dur, src, title, detail, gold)


def test_round_up_six_minute_increments():
    assert [round_up(m) for m in (1, 6, 7, 12, 13, 61)] == [6, 6, 12, 12, 18, 66]


def test_strong_keyword_assigns():
    a = attribute_event(ev(1, 0, 10, "doc", "Brightwater term sheet v2.docx", "Series B"))
    assert a.matter == "2024-CO-0230"


def test_shared_client_is_left_for_review():
    a = attribute_event(ev(1, 0, 5, "email", "Delmar follow-ups", "Following up on Delmar"))
    assert a.matter is None and set(a.candidates) == {"2024-CV-0412", "2024-TX-0188"}


def test_neighbours_resolve_ambiguous_event():
    evs = [ev(1, 0, 10, "doc", "Delmar MSA redline v5.docx", "indemnification"),
           ev(2, 12, 5, "email", "Delmar follow-ups", "Following up on Delmar")]
    assert [a.matter for a in attribute(evs)] == ["2024-TX-0188", "2024-TX-0188"]


def test_neighbours_that_disagree_do_not_resolve():
    evs = [ev(1, 0, 10, "doc", "Delmar MSA redline v5.docx", "indemnification"),
           ev(2, 11, 5, "email", "Delmar follow-ups", "Following up on Delmar"),
           ev(3, 17, 10, "doc", "Delmar MSJ opposition", "summary judgment")]
    assert attribute(evs)[1].matter is None


def test_non_billable():
    assert attribute_event(ev(1, 0, 5, "email", "Firm newsletter", "Weekly firm newsletter")).matter == "NB"


def test_session_breaks_on_gap_and_matter_change():
    evs = [ev(1, 0, 10, "doc", "a", ""), ev(2, 12, 5, "doc", "b", ""), ev(3, 60, 5, "doc", "c", ""),
           ev(4, 66, 5, "doc", "d", "")]
    entries = group(evs, ["M", "M", "M", "N"])
    assert [(e.event_ids, e.billed_min) for e in entries] == [(["e1", "e2"], 18), (["e3"], 6), (["e4"], 6)]


def test_override_changes_hours():
    evs = generate_day(7)
    base = run(evs)
    q = base["review"]
    assert q
    over = run(evs, {q[0]["event_id"]: q[0]["candidates"][0]})
    assert len(over["review"]) == len(q) - 1
    assert over["active_min"] > base["active_min"]


def test_template_and_validator():
    evs = [ev(1, 0, 10, "doc", "Brightwater term sheet v2.docx", "Marked up Series B term sheet")]
    assert desc.template(evs) == "Drafted and revised Brightwater term sheet v2."
    assert desc.validate("Revised the Brightwater term sheet.", "2024-CO-0230", evs) is None
    assert "number" in desc.validate("Revised term sheet for 45 minutes.", "2024-CO-0230", evs)
    assert "name" in desc.validate("Revised the term sheet for Acme.", "2024-CO-0230", evs)
    assert desc.validate("One. Two.", "2024-CO-0230", evs) == "more than one sentence"
    assert desc.validate("Reviewed Harbor Logistics v. Delmar Freight.", "2024-CV-0412",
                         [ev(1, 0, 5, "doc", "Harbor Logistics v. Delmar Freight", "")]) is None


def test_call_template_reads_naturally():
    e = ev(1, 0, 10, "call", "Call with Ms. Lindqvist", "")
    assert desc.template([e]) == "Telephone conference with Ms. Lindqvist."


def test_describe_falls_back_when_no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    evs = [ev(1, 0, 10, "doc", "Brightwater term sheet v2.docx", "Series B")]
    d = desc.describe("2024-CO-0230", evs)
    assert d["source"] == "template" and d["tier"] == "offline"


def test_describe_rejects_ungrounded_model_text(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("Met with Zed Corp for 40 minutes.", "fallback", "small model"))
    evs = [ev(1, 0, 10, "doc", "Brightwater term sheet v2.docx", "Series B")]
    d = desc.describe("2024-CO-0230", evs)
    assert d["source"] == "template" and d["rejected"]["reason"]


def test_describe_accepts_grounded_model_text(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("Revised the Brightwater term sheet.", "fallback", "small model"))
    evs = [ev(1, 0, 10, "doc", "Brightwater term sheet v2.docx", "Series B")]
    d = desc.describe("2024-CO-0230", evs)
    assert d["source"] == "model" and d["tier"] == "fallback"


def test_propose_must_name_one_listed_matter(monkeypatch):
    e = ev(1, 0, 5, "email", "Delmar follow-ups", "x")
    cands = ["2024-CV-0412", "2024-TX-0188"]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("2024-TX-0188", "fallback", ""))
    assert desc.propose_matter(e, [], cands)["matter"] == "2024-TX-0188"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("2024-ES-0071", "fallback", ""))
    assert desc.propose_matter(e, [], cands)["matter"] is None
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("both 2024-CV-0412 and 2024-TX-0188", "fallback", ""))
    assert desc.propose_matter(e, [], cands)["matter"] is None


def test_eval_is_deterministic_and_passes_gate():
    r = evaluate()
    assert r["events"] == evaluate()["events"]
    assert gate(r) == []
    assert r["wrong_assign_rate"] > 0
