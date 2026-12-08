import re

import pytest

from dmemo.corpus import BUNDLES, KEY, bundle_demo
from dmemo.extract import VARIANTS, extract_all, extract_term, verify
from dmemo.index import Index
from dmemo.ocr import make_scan, repair
from dmemo.redact import redact
from dmemo.terms import BY_KEY


def test_scan_roundtrip_recovers_text_and_keeps_numbers():
    src = ("The Term of this Lease shall be 45 years.\n\nground rent is $1,010 per acre per year. The Landowner "
           "shall own the more room for solar power on the floor of the lessor.")
    page = make_scan(src, 1)
    text, info = repair(page)
    assert info["rotation"] == 90 and info["repaired_chars"] > 0
    flat = " ".join(text.split())
    assert "$1,010 per acre per year" in flat and "ground rent" in flat


@pytest.mark.parametrize("turns", [1, 2, 3])
def test_every_rotation_is_detected(turns):
    text, info = repair(make_scan("The tenant shall pay rent to the landowner and the lease is in force.", turns))
    assert info["rotation"] == turns * 90
    assert "tenant shall pay rent" in " ".join(text.split())


def test_without_repair_scan_is_unreadable():
    text, _ = repair(make_scan("ground rent is $1,010 per acre per year", 1), enabled=False)
    assert "ground rent" not in " ".join(text.split())


def test_pii_redacted_before_indexing(index):
    blob = " ".join(p.text for d in index.docs.values() for p in d.pages) + " ".join(c.text for c in index.chunks)
    for raw in ("412-55-9087", "(555) 013-4477", "landowner.contact@example.com", "4471029983"):
        assert raw not in blob
    assert "[SSN]" in blob and "[PHONE]" in blob and "[EMAIL]" in blob and "[ACCT]" in blob


def test_redact_counts():
    t, n = redact("call 555-123-4567 or a@b.co, ssn 123-45-6789")
    assert n == {"SSN": 1, "PHONE": 1, "EMAIL": 1} and "123-45" not in t


def test_every_found_claim_cites_text_that_exists(index):
    found = [c for c in extract_all(index) if c["status"] == "found"]
    assert len(found) >= 12
    for c in found:
        page = index.docs[c["doc"]].pages[c["page"] - 1].text
        assert page[c["start"]:c["end"]] == c["quote"]
        assert verify(index, {**c, "raw": c["quote"]})


def test_tampered_citation_fails_verification(index):
    c = extract_term(index, BY_KEY["ppa_price"])
    assert verify(index, {**c, "raw": c["quote"]})
    assert not verify(index, {**c, "raw": c["quote"], "start": c["start"] + 1})
    assert not verify(index, {**c, "raw": c["quote"], "page": 99})


def test_values_match_answer_key(index):
    got = {c["term"]: c for c in extract_all(index)}
    for key, k in KEY.items():
        c = got[key]
        if k["value"] is None or k.get("unreadable"):
            assert c["status"] in ("not_found", "review") and c["value"] is None, key
        else:
            assert (c["value"], c["doc"], c["page"]) == (k["value"], k["doc"], k["page"]), key


def test_amendment_chain_takes_latest_and_lists_superseded(index):
    c = extract_term(index, BY_KEY["ground_rent"])
    assert c["value"] == "$1,010" and c["doc"] == "D3" and c["scan"]
    assert [s["value"] for s in c["supersedes"]] == ["$850", "$925"]


def test_unreadable_amendment_clause_routes_not_stale_value(index):
    c = extract_term(index, BY_KEY["lease_term"])
    assert c["status"] == "review" and c["value"] is None
    assert "40 years" in c["reason"] and "cannot be read" in c["reason"]
    stale = extract_term(index, BY_KEY["lease_term"], VARIANTS["no_unreadable_check"])
    assert stale["value"] == "40 years"


def test_decoy_email_is_not_a_source(index):
    c = extract_term(index, BY_KEY["ground_rent"])
    assert c["doc"] != "D8" and "$900" not in str(c)


def test_absent_terms_never_return_a_value(index):
    for key in ("purchase_option", "ppa_curtailment_cap", "decommissioning_bond", "ic_withdrawal_penalty"):
        c = extract_term(index, BY_KEY[key])
        assert c["status"] == "not_found" and c["value"] is None


def test_without_ocr_repair_scanned_terms_go_stale():
    ix = Index(bundle_demo(), ocr_repair=False)
    c = extract_term(ix, BY_KEY["ground_rent"], VARIANTS["no_ocr_repair"])
    assert c["value"] == "$925"


def test_retrieval_is_scoped_to_document_types(index):
    hits = index.search("ground rent per acre", ("ppa",), k=10)
    assert hits and all(h["chunk"].dtype == "ppa" for h in hits)


def test_tenant_corpora_are_separate():
    other = Index(BUNDLES["other-fund"]())
    mine = Index(bundle_demo())
    assert not any("Nightjar" in c.text for c in mine.chunks)
    assert not any("Sunfield" in c.text for c in other.chunks)
    assert any(re.search(r"\$1 per acre", c.text) for c in other.chunks)
