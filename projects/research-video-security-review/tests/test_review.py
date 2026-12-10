from datetime import date

import pytest

from rvsr import review


@pytest.mark.parametrize("design", review.DESIGNS, ids=lambda d: d["id"])
def test_sample_designs_find_exactly_the_expected_gaps(design):
    r = review.review(design["text"])
    assert sorted(f["id"] for f in r["findings"] if f["status"] == "gap") == design["gaps"]


def test_high_gap_holds_release_and_hardened_design_ships():
    assert review.review(review.DESIGNS[0]["text"])["verdict"].startswith("Hold")
    assert review.review(review.DESIGNS[5]["text"])["verdict"].startswith("Ship:")


def test_negated_control_does_not_close_a_gap():
    r = review.review("Participants sign in with a one-time code and there is no rate limit.")
    assert [f["status"] for f in r["findings"] if f["id"] == "T05"] == ["gap"]


def test_report_dates_follow_severity():
    p = review.risk_report(date(2030, 1, 1))
    assert p["rows"] and all(r["due"] == ("2030-01-08" if r["severity"] == "high" else "2030-01-31") for r in p["rows"])


def test_narration_must_cite_only_open_gaps_and_no_numbers():
    r = review.review(review.DESIGNS[0]["text"])
    assert review.verify_narration("Fix [T01] first.", r)[0]
    assert not review.verify_narration("Fix [T12] first.", r)[0]
    assert not review.verify_narration("Fix [T01], 40 users affected.", r)[0]
    assert not review.verify_narration("Fix it.", r)[0]
