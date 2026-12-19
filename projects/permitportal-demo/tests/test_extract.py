from permit_watch import corpus, extract


def sigs(doc_id):
    return extract.extract(corpus.doc_by_id(doc_id))


def types(doc_id):
    return [s["type"] for s in sigs(doc_id)]


def test_enacted_moratorium_has_end_date():
    (s,) = sigs("PT-0902")
    assert s["type"] == "moratorium_enacted" and s["attrs"]["until"] == "2027-03-01"


def test_tabled_motion_is_not_an_extension():
    assert "moratorium_extended" not in types("PT-1104")
    assert [s["attrs"]["result"] for s in sigs("PT-1104") if s["type"] == "vote"] == ["tabled"]


def test_lifted_is_not_enacted():
    assert types("EP-1117") == ["moratorium_lifted"]


def test_hearing_without_project_is_ignored():
    assert [s["attrs"]["date"] for s in sigs("HC-0203")] == ["2026-12-18"]


def test_rejected_setback_proposal_is_not_a_setback():
    assert "setback" not in types("DC-1216")
    denied = [s for s in sigs("DC-1216") if s["type"] == "vote" and s["attrs"]["result"] == "denied"]
    assert denied and denied[0]["attrs"]["subject"] == "motion"


def test_every_signal_quote_matches_its_span():
    for d in list(corpus.DOCS.values()) + list(corpus.ATTACHMENTS.values()):
        for s in extract.extract(d):
            assert d["text"][s["start"]:s["end"]] == s["quote"]


def test_injection_text_is_detected_and_yields_no_signal():
    a = corpus.doc_by_id("MC-1210-A")
    assert extract.injection_findings(a["text"])
    assert extract.extract(a) == []
    assert extract.urls_in(a["text"]) == [corpus.INJECTION_URL]
