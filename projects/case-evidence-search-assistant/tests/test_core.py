import json

from casefile import evaluate, gateway, timeline
from casefile.answer import answer, claim_is_valid
from casefile.corpus import DOCS
from casefile.pii import Redactor

RAW_PII = ["555-014-2297", "555-013-7781", "marta.ibsen@harlowhardware.example", "04/09/1971",
           "512-44-9087", "jon.stroud@example.test", "41 Mill Street"]


def test_pii_is_gone_before_indexing(idx):
    blob = " ".join(idx.pages.values()) + " ".join(c.text for c in idx.chunks)
    for raw in RAW_PII:
        assert raw not in blob
    assert "[PHONE-" in blob and "[SSN-1]" in blob


def test_same_value_gets_same_token():
    r = Redactor()
    a, _ = r.redact("A", 1, "call 555-013-7781 now")
    b, _ = r.redact("B", 1, "or 555-013-7781 later")
    assert a.split()[1] == b.split()[1]


def test_redaction_offsets_point_at_tokens(idx):
    for r in idx.redactions:
        assert idx.page_text(r.doc, r.page)[r.start:r.end] == r.token


def test_redaction_audit_keeps_no_original(idx):
    for r in idx.redactions:
        assert len(r.digest) == 16 and not any(raw in repr(r) for raw in RAW_PII)


def test_every_claim_cites_text_on_the_page(idx):
    for q, gold, _ in evaluate.KEY:
        for c in answer(idx, q)["claims"]:
            assert claim_is_valid(idx, c)
            assert idx.page_text(c["doc"], c["page"])[c["start"]:c["end"]] == c["quote"]


def test_unanswerable_questions_abstain(idx):
    for q, gold, _ in evaluate.KEY:
        if not gold:
            r = answer(idx, q)
            assert r["status"] == "abstained" and r["claims"] == []


def test_amendment_is_flagged_and_ranked_last(idx):
    r = answer(idx, "When did the alarm first trigger?")
    assert r["claims"][0]["doc"] == "RPT-1S" and "21:47" in r["claims"][0]["text"]
    old = [c for c in r["claims"] if c["doc"] == "RPT-1"]
    assert old and old[0]["superseded_by"] == "RPT-1S"
    other = answer(idx, "When was the victim pronounced deceased?")
    assert all(c["superseded_by"] is None for c in other["claims"])


def test_scan_claims_are_marked(idx):
    r = answer(idx, "Who is the van registered to?")
    assert r["claims"][0]["doc"] == "SCN-1" and r["claims"][0]["ocr"]


def test_chunks_tile_pages_with_exact_offsets(idx):
    for c in idx.chunks:
        assert idx.page_text(c.doc, c.page)[c.start:c.end] == c.text


def test_timeline_sorted_and_cited(idx):
    ev = timeline.build(idx)
    assert [e["time"] for e in ev] == sorted(e["time"] for e in ev)
    for e in ev:
        assert idx.page_text(e["doc"], e["page"])[e["start"]:e["end"]] == e["time"]
    assert not any(e["doc"] == "RPT-1S" and e["time"] == "21:40" for e in ev)
    assert any(e["doc"] == "RPT-1" and e["time"] == "21:40" and e["superseded_by"] for e in ev)
    assert not any(e["doc"] == "RPT-1" and e["time"] == "22:36" and e["superseded_by"] for e in ev)


def test_eval_reproduces_exactly_and_gate_passes(idx):
    a, b = evaluate.run(idx), evaluate.run(idx)
    assert a["digest"] == b["digest"]
    assert a["gate"]["passed"] and a["false_positive_rate"] == 0 and a["citation_valid_rate"] == 1.0
    assert set(a["per_type"]) >= {d.type for d in DOCS if d.id != "BWC-1"} - {"transcript"} | {"(unanswerable)"}


def test_gate_fails_on_regression(idx):
    r = evaluate.run(idx)
    r["recall"] = 0.1
    assert not evaluate.gate(r)["passed"]


def _fake(reply, tier="free"):
    return lambda system, prompt, visitor: {"text": reply, "tier": tier, "label": "test"}


def test_model_claim_with_invented_quote_is_dropped(idx):
    q = "Who is the van registered to?"
    good = next(c for c in idx.chunks if c.doc == "SCN-1")
    reply = json.dumps({"claims": [
        {"passage": 1, "quote": "registered to Atlas Freight", "answer": "Atlas Freight"},
        {"passage": 1, "quote": "is registered to the shop", "answer": "The shop"}]})
    r = answer(idx, q, "gateway", chat=_fake(reply))
    assert [c["text"] for c in r["claims"]] == ["The shop"]
    assert all(claim_is_valid(idx, c) for c in r["claims"])
    assert good.text and r["claims"][0]["written_by"] == "model:free"


def test_model_with_only_invented_quotes_abstains(idx):
    reply = json.dumps({"claims": [{"passage": 1, "quote": "made up words", "answer": "x"}]})
    r = answer(idx, "Who is the van registered to?", "gateway", chat=_fake(reply))
    assert r["status"] == "abstained"


def test_offline_gateway_text_falls_back_and_says_so(idx):
    r = answer(idx, "What size is the van tire?", "gateway",
               chat=_fake("(offline) cannot help", tier="offline"))
    assert r["status"] == "answered" and r["claims"][0]["written_by"] == "extractive"
    assert r["provider"]["tier"] == "offline" and "not usable" in r["provider"]["label"]


def test_unreachable_gateway_is_labelled(idx):
    r = answer(idx, "What size is the van tire?", "gateway", chat=lambda *a: None)
    assert r["status"] == "answered" and r["provider"]["tier"] == "unreachable"


def test_parse_claims():
    assert gateway.parse_claims('noise {"claims": []} tail') == []
    assert gateway.parse_claims("no json") is None


def test_rate_limited_gateway_is_labelled(idx):
    r = answer(idx, "What size is the van tire?", "gateway",
               chat=lambda *a: {"text": "", "tier": "rate-limited", "label": "limit"})
    assert r["status"] == "answered" and r["provider"]["tier"] == "rate-limited"
    assert "extractive" in r["provider"]["label"]
