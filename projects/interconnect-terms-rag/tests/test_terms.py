import pytest

from ictrag import evalrun, terms
from ictrag.ingest import Page, corpus


@pytest.fixture(scope="module")
def pages():
    return corpus()


def test_latest_signed_amendment_governs_and_draft_is_ignored(pages):
    r = terms.resolve(pages, "escalator")
    assert (r["value"], r["citation"]["doc"]) == ("2.5", "lease-amendment-1")
    assert [m["status"] for m in r["chain"]] == ["superseded", "governs", "ignored: not signed"]


def test_citation_span_is_the_quote(pages):
    for t in terms.TERMS:
        c = terms.resolve(pages, t.key)["citation"]
        page = next(p for p in pages if (p.doc, p.number) == (c["doc"], c["page"]))
        assert page.text[c["span"][0]:c["span"][1]] == c["quote"]


def test_unreadable_amendment_date_abstains():
    pages = (
        Page("ground-lease", 1, "Status: EXECUTED. Effective Date: March 14, 2022. Rent shall increase by 2.0% per year."),
        Page("lease-amendment-1", 1, "Status: EXECUTED. Effective Date: Nov by 2025. Rent shall increase by 2.5% per year."),
    )
    r = terms.resolve(pages, "escalator")
    assert not r["found"]
    assert {m["status"] for m in r["chain"]} == {"order unknown: expert review"}


def test_gate_passes_shipped_and_blocks_each_shortcut(pages):
    shipped = evalrun.run(pages)
    assert shipped["passed"], shipped["failures"]
    assert len(shipped["rows"]) == 20
    for v in ("drafts", "no_amendments", "no_ocr"):
        assert not evalrun.run(pages, v)["passed"], v


def test_expert_correction_joins_the_gate(pages):
    extra = [{"id": "e1", "class": "expert", "key": "escalator", "q": "x", "expected": "3.0"}]
    assert not evalrun.run(pages, extra=extra)["passed"]


def test_governance_filter_helps_retrieval(pages):
    r = evalrun.retrieval(pages)
    assert r["governed@1"] >= r["bm25@1"]
    assert r["governed@3"] == 1.0
