import re

import pytest

from vsar.corpus import BUNDLES, KEY, bundle_demo
from vsar.extract import VARIANTS, extract_all, extract_term, verify
from vsar.index import Index
from vsar.ocr import make_scan, repair
from vsar.redact import redact
from vsar.terms import BY_KEY


def test_scan_roundtrip_recovers_text_and_keeps_numbers():
    src = ("Delivery now takes 30 weeks from the start date.\n\nThe fixed price is now $230,000 for all four "
           "phases and the rest of the proposal is in force for the client.")
    text, info = repair(make_scan(src, 1))
    assert info["rotation"] == 90 and info["repaired_chars"] > 0
    flat = " ".join(text.split())
    assert "$230,000" in flat and "takes 30 weeks" in flat


@pytest.mark.parametrize("turns", [1, 2, 3])
def test_every_rotation_is_detected(turns):
    text, info = repair(make_scan("The client shall pay the price to the agency and this is in force for the term.", turns))
    assert info["rotation"] == turns * 90
    assert "shall pay the price" in " ".join(text.split())


def test_without_repair_scan_is_unreadable():
    text, _ = repair(make_scan("Delivery now takes 30 weeks from the start date", 1), enabled=False)
    assert "takes 30 weeks" not in " ".join(text.split())


def test_child_and_parent_data_redacted_before_indexing(index):
    blob = " ".join(p.text for d in index.docs.values() for p in d.pages) + " ".join(c.text for c in index.chunks)
    for raw in ("04/12/2013", "(555) 013-4477", "maria.lopez@example.com"):
        assert raw not in blob
    assert "[DOB]" in blob and "[PHONE]" in blob and "[EMAIL]" in blob


def test_redact_counts():
    t, n = redact("call 555-123-4567 or a@b.co, ssn 123-45-6789, born 01/02/2012")
    assert n == {"SSN": 1, "PHONE": 1, "EMAIL": 1, "DOB": 1} and "2012" not in t


def test_every_found_claim_cites_text_that_exists(index):
    found = [c for c in extract_all(index) if c["status"] == "found"]
    assert len(found) >= 30
    for c in found:
        page = index.docs[c["doc"]].pages[c["page"] - 1].text
        assert page[c["start"]:c["end"]] == c["quote"]
        assert verify(index, {**c, "raw": c["quote"]})


def test_tampered_citation_fails_verification(index):
    c = extract_term(index, BY_KEY["render_price"])
    assert verify(index, {**c, "raw": c["quote"]})
    assert not verify(index, {**c, "raw": c["quote"], "start": c["start"] + 1})
    assert not verify(index, {**c, "raw": c["quote"], "page": 99})


def test_values_match_answer_key(index):
    got = {c["term"]: c for c in extract_all(index)}
    assert set(got) == set(KEY)
    for key, k in KEY.items():
        c = got[key]
        if k["value"] is None or k.get("unreadable"):
            assert c["status"] in ("not_found", "review") and c["value"] is None, key
        else:
            assert (c["value"], c["doc"], c["page"]) == (k["value"], k["doc"], k["page"]), key


def test_change_order_supersedes_delivery_time(index):
    c = extract_term(index, BY_KEY["agency_weeks"])
    assert c["value"] == "30 weeks" and c["doc"] == "D5" and c["scan"]
    assert [s["value"] for s in c["supersedes"]] == ["26 weeks"]


def test_unreadable_price_routes_not_stale_value(index):
    c = extract_term(index, BY_KEY["agency_price"])
    assert c["status"] == "review" and c["value"] is None
    assert "$214,000" in c["reason"] and "cannot be read" in c["reason"]
    stale = extract_term(index, BY_KEY["agency_price"], VARIANTS["no_unreadable_check"])
    assert stale["value"] == "$214,000"


def test_decoy_email_price_is_not_a_source(index):
    c = extract_term(index, BY_KEY["render_price"])
    assert c["doc"] == "D2" and "$0.25" not in str(c)


def test_absent_terms_never_return_a_value(index):
    for key in ("custom_voice_price", "school_official", "biometric_notice", "deletion_process",
                "definition_of_done", "remote_update"):
        c = extract_term(index, BY_KEY[key])
        assert c["status"] == "not_found" and c["value"] is None


def test_without_ocr_repair_scanned_terms_go_stale():
    ix = Index(bundle_demo(), ocr_repair=False)
    assert extract_term(ix, BY_KEY["agency_weeks"], VARIANTS["no_ocr_repair"])["value"] == "26 weeks"
    assert extract_term(ix, BY_KEY["clip_correct"], VARIANTS["no_ocr_repair"])["status"] == "not_found"


def test_retrieval_is_scoped_to_document_types(index):
    hits = index.search("price per rendered minute", ("agency_proposal",), k=10)
    assert hits and all(h["chunk"].dtype == "agency_proposal" for h in hits)


def test_tenant_corpora_are_separate():
    other = Index(BUNDLES["other-platform"]())
    mine = Index(bundle_demo())
    assert not any("Nightjar" in c.text for c in mine.chunks)
    assert not any("PlayReel" in c.text for c in other.chunks)
    assert any(re.search(r"9 pilot customers", c.text) for c in other.chunks)
