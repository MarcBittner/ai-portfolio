from psrw import evaluation, review


def ids(r, status):
    return {f.id for f in r.findings if f.status == status}


def test_public_link_design_has_open_gaps_and_tier_one():
    d = evaluation.SET["designs"][0]
    r = review.review(d["text"])
    assert ids(r, "gap") == {"T01", "T06", "T10", "T15"}
    assert r.tier.startswith("Tier 1")
    assert all(f.trigger for f in r.findings)


def test_stated_controls_close_the_gap_and_quote_the_sentence():
    r = review.review(evaluation.SET["designs"][1]["text"])
    assert not r.gaps
    assert r.tier.startswith("Tier 3")
    assert "allowlist" in next(f for f in r.findings if f.id == "T03").control


def test_internal_medium_gap_is_tier_two():
    r = review.review("The ops team keeps an internal tool where staff use an api key to read results.")
    assert ids(r, "gap") == {"T08"}
    assert r.tier.startswith("Tier 2")


def test_no_trigger_means_no_findings():
    r = review.review("This page changes the colour of the header button for the settings screen.")
    assert r.findings == [] and r.tier.startswith("Tier 3")


def test_narration_must_cite_only_open_gaps_and_no_new_numbers():
    r = review.review(evaluation.SET["designs"][0]["text"])
    assert review.verify_narration("Fix [T01] and [T06] first.", r)[0]
    assert not review.verify_narration("Fix [T03] first.", r)[0]
    assert not review.verify_narration("There are 7 issues, see [T01].", r)[0]
    assert not review.verify_narration("Fix everything.", r)[0]
    assert "[T01]" in review.fallback_summary(r)
