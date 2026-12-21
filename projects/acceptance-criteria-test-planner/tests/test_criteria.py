from actp import criteria, parser
from actp.samples import SAMPLES


def test_vague_terms_flagged_and_measurable_passes():
    vague = criteria.check_criterion("The refund should be fast and the page should feel easy to use")
    assert vague.measurable is False and set(vague.vague_terms) == {"fast", "easy"}
    ok = criteria.check_criterion("A failed card charge is retried up to 3 times on days 1, 3 and 7")
    assert ok.measurable is True and "negative path" in ok.covers and "edge cases" in ok.covers


def test_story_states():
    rel = parser.parse_scope(SAMPLES[0]["text"])
    got = {s.sid: criteria.analyze_story(s) for s in rel.stories}
    assert got["S1"].state == "complete" and got["S1"].gaps == []
    assert got["S2"].state == "partial" and got["S2"].gaps == ["edge cases"]
    assert got["S3"].state == "partial" and got["S3"].gaps == ["edge cases", "negative path"]
    assert got["S4"].state == "vague"
    assert set(got["S4"].gaps) == {"edge cases", "negative path", "permission check", "data validation"}
    assert got["S6"].state == "missing" and set(got["S6"].gaps) == {"happy path", "edge cases", "negative path", "data validation"}


def test_permission_and_data_expectations_come_from_story_words():
    rel = parser.parse_scope("Story: Admin role editor\nCriteria:\n- Only an owner can assign the role\n- A non-owner is denied\n")
    chk = criteria.analyze_story(rel.stories[0])
    assert chk.expected == ["happy path", "edge cases", "negative path", "permission check"]
    assert chk.state == "partial" and chk.gaps == ["edge cases"]


def test_measurable_criterion_with_number_is_not_vague():
    c = criteria.check_criterion("A tracking link redirects within 300 milliseconds")
    assert c.measurable and "edge cases" in c.covers
