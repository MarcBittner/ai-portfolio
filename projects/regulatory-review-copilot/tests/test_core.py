import json

import pytest

from regreview import agents, evaluate, gateway
from regreview.agents import Config, Pipeline, to_result
from regreview.cases import CASES, GUIDED
from regreview.corpus import DOCS
from regreview.ingest import build_corpus, redact, repair_ocr
from regreview.search import Index, SearchConfig

CORPUS = build_corpus()
INDEX = Index(CORPUS)
PIPE = Pipeline(INDEX)


def ask(q, engine="offline", pipe=PIPE):
    return to_result(pipe, pipe.run(q, engine))


def test_every_answered_claim_cites_text_that_exists():
    answered = 0
    for case in CASES:
        r = ask(case.question)
        if r["status"] != "answered":
            continue
        answered += 1
        c = r["citation"]
        page = CORPUS.page_text(c["doc_id"], c["page"])
        assert page[c["start"]:c["end"]] == c["quote"]
        assert r["answer"].lower() in c["quote"].lower()
    assert answered >= 20


@pytest.mark.parametrize("q", [c.question for c in CASES if c.doc is None] + [GUIDED[2], GUIDED[3]])
def test_unanswerable_questions_abstain(q):
    r = ask(q)
    assert r["status"] == "abstained" and r["answer"] is None and r["citation"] is None
    assert r["reason"]


def test_latest_amendment_wins_and_lists_superseded():
    r = ask("What is the planned sample size?")
    assert r["answer"] == "180" and r["citation"]["doc_id"] == "protocol-amend-2"
    assert {s["doc_id"] for s in r["superseded"]} >= {"protocol-v1"}
    assert ask("What is the maximum daily dose?")["answer"] == "150 mg"


def test_version_rule_off_cites_a_superseded_document():
    pipe = Pipeline(INDEX, Config(resolve_versions=False))
    assert ask("What is the maximum daily dose?", pipe=pipe)["citation"]["doc_id"] != "protocol-amend-2"


def test_scan_ocr_noise_is_repaired_before_indexing():
    assert repair_ocr("limit | 4O U/L and 1O5")[0] == "limit | 40 U/L and 105"
    r = ask("What is the upper limit of normal for alanine aminotransferase?")
    assert r["answer"] == "40 U/L" and r["citation"]["doc_id"] == "lab-scan"


def test_pii_is_redacted_before_indexing_and_never_returned():
    text, counts = redact("SSN 123-45-6789 jane@example.org 415-555-0142")
    assert counts == {"SSN": 1, "EMAIL": 1, "PHONE": 1} and "123-45" not in text
    blob = " ".join(p.text for p in CORPUS.pages.values()) + " ".join(u.index_text for u in CORPUS.units)
    for secret in ("123-45-6789", "jane.roe@example.org", "415-555-0142", "john.doe@example.org"):
        assert secret not in blob
    r = ask("What events were reported for subject 1021?")
    assert "hepatic enzyme elevation" in r["answer"] and "6789" not in json.dumps(r)


def test_table_rows_carry_their_header_into_the_index():
    row = next(u for u in CORPUS.units if u.kind == "row" and "Accelerated" in u.text)
    assert "Duration: 6 months" in row.index_text


def test_all_documents_have_units():
    assert {u.doc_id for u in CORPUS.units} == {d.id for d in DOCS}


def test_retrieval_modes_return_ranked_units():
    for mode in ("hybrid", "bm25", "dense"):
        hits = INDEX.search("shelf life", SearchConfig(mode))
        assert hits and hits[0][0].doc_id == "cmc-stability"


def test_eval_reproduces_baseline_exactly():
    rep = evaluate.run(INDEX, Config())
    base = evaluate.load_baseline()
    assert rep["overall"] == base["overall"] and rep["by_type"] == base["by_type"]
    assert evaluate.gate(rep, base)["pass"]


def test_gate_blocks_bad_changes():
    base = evaluate.load_baseline()
    for name in ("no-rerank", "no-version-rule", "no-abstain-gate"):
        rep = evaluate.run(INDEX, evaluate.VARIANTS[name][1])
        assert not evaluate.gate(rep, base)["pass"], name


def test_eval_reports_false_positive_rate_per_type():
    rep = evaluate.run(INDEX, evaluate.VARIANTS["no-abstain-gate"][1])
    assert rep["overall"]["fp_rate"] == 1.0
    assert rep["by_type"]["labeling"]["fp_rate"] == 1.0


def _fake_gateway(monkeypatch, reply, tier="free"):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: (reply, tier, "label"))


def test_llm_answer_with_real_quote_is_accepted(monkeypatch):
    _fake_gateway(monkeypatch, json.dumps({"unit": 0, "answer": "150 mg",
                                           "quote": "reduced from 200 mg to 150 mg"}))
    r = ask("What is the maximum daily dose?", engine="llm")
    assert r["engine"]["used"] == "llm" and r["answer"] == "150 mg"
    assert "reduced from 200 mg to 150 mg" in r["citation"]["quote"]


def test_llm_fabricated_quote_is_rejected(monkeypatch):
    _fake_gateway(monkeypatch, json.dumps({"unit": 0, "answer": "900 mg", "quote": "dosing up to 900 mg"}))
    r = ask("What is the maximum daily dose?", engine="llm")
    assert r["engine"]["used"] == "offline" and r["answer"] == "150 mg"
    assert "not found in the cited page text" in r["engine"]["label"]


def test_llm_abstention_is_respected_and_garbage_falls_back(monkeypatch):
    _fake_gateway(monkeypatch, '{"answer": null}')
    assert ask("What is the maximum daily dose?", engine="llm")["status"] == "abstained"
    _fake_gateway(monkeypatch, "I think it is 150 mg")
    r = ask("What is the maximum daily dose?", engine="llm")
    assert r["status"] == "answered" and r["engine"]["used"] == "offline"


def test_gateway_down_falls_back_with_honest_label(monkeypatch):
    def boom(*a, **k):
        raise gateway.GatewayError("rate-limited")
    monkeypatch.setattr(gateway, "chat", boom)
    r = ask("What is the maximum daily dose?", engine="llm")
    assert r["answer"] == "150 mg" and "unavailable: rate-limited" in r["engine"]["label"]


def test_find_helper_is_case_insensitive():
    assert agents._find("The Maximum dose", "maximum DOSE") == (4, 16)
