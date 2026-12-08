import pytest

from sqa.answer import answer_question, build_prompt, lookup_library, verify_citations, verify_draft
from sqa.kb import load_kb, redact
from sqa.retrieve import Index


@pytest.fixture(scope="module")
def index():
    sections, _ = load_kb()
    return Index(sections)


def test_answer_cites_a_verbatim_span(index):
    r = answer_question(index, "Is customer data encrypted at rest?")
    assert r.status == "answered"
    assert r.evidence[0].section_id == "enc.rest"
    assert "AES-256" in r.answer
    assert verify_citations(r, index)
    ev = r.evidence[0]
    assert ev.section_text[ev.start:ev.end] == ev.text


@pytest.mark.parametrize("q", [
    "Do you hold FedRAMP High authorization?",
    "Do you operate a public bug bounty program?",
    "Do you support SAML single sign-on for customer users?",
])
def test_unanswerable_abstains_without_a_value(index, q):
    r = answer_question(index, q)
    assert r.status == "abstain"
    assert r.answer == "" and r.evidence == [] and r.short is None


def test_stale_source_goes_to_review_not_auto_answer(index):
    r = answer_question(index, "Do you run security reviews of your subprocessors?")
    assert r.evidence[0].stale
    assert r.status == "needs_review"
    assert "months ago" in r.reason


def test_yes_no_short_answer_follows_negation(index):
    assert answer_question(index, "Are you ISO 27001 certified?").short == "No"
    assert answer_question(index, "Do you encrypt customer data at rest?").short == "Yes"


def test_old_library_answer_is_not_reused_and_is_flagged(index):
    lib = [{"id": "x", "question": "Do you support TLS 1.0 or TLS 1.1 for legacy integrations?",
            "answer": "Yes.", "approved": "2024-02-09", "source": "enc.transit"}]
    r = answer_question(index, "Do you support TLS 1.0 or TLS 1.1 for legacy integrations?", library=lib)
    assert r.library["fresh"] is False
    assert r.short == "No"
    assert any("not reused" in n for n in r.notes)


def test_fresh_library_answer_is_reused(index):
    lib = [{"id": "h-1", "question": "How often are backups tested?", "answer": "Every six months.",
            "approved": "2026-11-20", "source": "bcp.backup"}]
    r = answer_question(index, "How often are backups tested?", library=lib)
    assert r.status == "answered" and r.answer == "Every six months."
    assert r.drafted_by == "approved library answer"


def test_library_lookup_needs_similar_question():
    lib = [{"id": "a", "question": "Do you perform background checks on employees?", "answer": "Yes",
            "approved": "2026-05-03"}]
    assert lookup_library(lib, "Do you encrypt backups?")[0] is None
    assert lookup_library(lib, "Are background checks performed on employees?")[0] is not None


def test_pii_is_redacted_before_indexing(index):
    text, n = redact("mail sec-lead@example.com or +1 415-555-0142 from 10.20.30.40")
    assert n == 3 and "@" not in text and "415" not in text and "10.20" not in text
    for s in index.sections:
        assert "@" not in s.text and "415-555" not in s.text and "10.20.30.40" not in s.text


def _with_evidence(index):
    r = answer_question(index, "How soon after confirming a security incident do you notify affected customers?")
    assert r.status == "answered" and r.evidence
    return r


def test_model_draft_with_unsupported_figure_is_rejected(index):
    r = _with_evidence(index)
    ok, why = verify_draft("We notify customers within 24 hours [E1].", r)
    assert not ok and "24" in why
    ok, _ = verify_draft("We notify customers within 72 hours [E1].", r)
    assert ok


def test_model_draft_needs_a_real_citation(index):
    r = _with_evidence(index)
    assert not verify_draft("We notify customers within 72 hours.", r)[0]
    assert not verify_draft("We notify within 72 hours [E7].", r)[0]
    assert not verify_draft("NOT_FOUND", r)[0]


def test_prompt_contains_only_retrieved_evidence(index):
    r = _with_evidence(index)
    system, prompt = build_prompt(r)
    assert "ONLY" in system and "[E1]" in prompt and "72 hours" in prompt
    assert "AES-256" not in prompt


def test_evidence_ids_are_not_mistaken_for_figures(index):
    r = _with_evidence(index)
    assert verify_draft("E1 Evidence [E1] says customers are told within 72 hours.", r)[0]
