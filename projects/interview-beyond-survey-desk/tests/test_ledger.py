"""The rule that decides what may be written down, on small studies whose answer is known beforehand."""
import pytest

from beyondsurvey import ledger
from beyondsurvey.coder import Reason

ASKED = [Reason("x", "Reason X", True, ("xx",))]
PLAIN = ledger.Settings(floor=0.05)


def study(spec, reasons=ASKED):
    """spec: (panel, order, how many people, origin, ticked). One interview for each person, weight 1."""
    rows, n = [], 0
    for panel, order, people, origin, ticked in spec:
        for _ in range(people):
            n += 1
            rows.append(ledger.Row(f"p{n}", panel, order, 1.0, "t", {}, {"x"} if ticked else set(),
                                   {"x": origin} if origin else {}, 1, 10))
    return ledger.build(rows, reasons, PLAIN)["reasons"][0]


def arms(first, second, **kw):
    """The same mix in both panels; each arm is a list of (people, origin, ticked)."""
    return study([(p, o, *cell) for p in "AB" for o, cells in (("interview_first", first), ("survey_first", second))
                  for cell in cells], **kw)


def test_stands_when_said_first_unticked_before_the_survey_in_both_panels():
    r = arms([(60, "own", False), (240, None, False)], [(60, "own", False), (240, None, False)])
    assert r["verdict"] == "write"
    assert r["steps"]["first"]["p"] == pytest.approx(0.2)
    assert r["steps"]["all"]["n"] == 1200
    assert r["steps"]["first"]["n"] == 600


def test_already_in_the_survey():
    r = arms([(100, "own", True), (200, None, False)], [(100, "own", True), (200, None, False)])
    assert r["verdict"] == "have"
    assert r["steps"]["all"]["p"] == 0


def test_rests_on_the_interviewers_words():
    r = arms([(60, "prompted", False), (3, "own", False), (237, None, False)],
             [(60, "prompted", False), (3, "own", False), (237, None, False)])
    assert r["steps"]["all"]["p"] == pytest.approx(0.21)
    assert r["steps"]["own"]["p"] == pytest.approx(0.01)
    assert r["verdict"] == "echo"


def test_carried_over_from_the_survey():
    r = arms([(9, "own", False), (291, None, False)], [(90, "own", False), (210, None, False)])
    assert r["verdict"] == "carry"
    assert r["order"]["d"] == pytest.approx(0.27)


def test_the_survey_first_arm_alone_cannot_sink_a_finding():
    # pooled count is 5.5 of 100 and fails, but the clean arm holds: the clean arm decides
    r = arms([(33, "own", False), (267, None, False)], [(300, None, False)])
    assert not r["steps"]["all"]["pass"]
    assert r["verdict"] == "write"


def test_only_one_panel():
    first = [("A", "interview_first", 6, "own", False), ("A", "interview_first", 294, None, False),
             ("B", "interview_first", 75, "own", False), ("B", "interview_first", 225, None, False)]
    assert study(first + [("A", "survey_first", 300, None, False), ("B", "survey_first", 300, None, False)]
                 )["verdict"] == "panel"


def test_a_failed_test_is_not_proof_of_a_difference():
    # the bar is 8.0 percent for n = 199 and 7.5 percent for n = 299.
    # Panel A has 7.5 and panel B has 11, but the two do not differ clearly
    r = study([("A", "interview_first", 15, "own", False), ("A", "interview_first", 185, None, False),
               ("B", "interview_first", 33, "own", False), ("B", "interview_first", 267, None, False),
               ("A", "survey_first", 200, None, False), ("B", "survey_first", 200, None, False)])
    assert [p["pass"] for p in r["panels"]] == [False, True]
    assert r["verdict"] == "open"
    assert r["need"] > 200


def test_a_reason_the_survey_never_asked_about_is_a_gap_not_a_win():
    r = arms([(60, "own", False), (240, None, False)], [(60, "own", False), (240, None, False)],
             reasons=[Reason("x", "Reason X", False, ("xx",))])
    assert r["verdict"] == "gap"


def test_room_for_coding_error_is_the_share_that_would_sink_it():
    r = arms([(60, "own", False), (240, None, False)], [(300, None, False)])
    # Wilson turned round: p* = 0.05 + 1.96 * sqrt(0.05 * 0.95 / 299) = 0.0747, so 1 - 0.0747 / 0.2 = 0.626
    assert r["room"] == pytest.approx(0.626, abs=1e-3)


def rows_for_groups(spec):
    """spec: (group, follow-ups, people, raised something new)"""
    out, n = [], 0
    for group, follow, people, new in spec:
        for _ in range(people):
            n += 1
            out.append(ledger.Row(f"p{n}", "A", "interview_first", 1.0, "t", {"school": group}, set(),
                                  {"x": "own"} if new else {}, follow, 10))
    return out


def test_a_gap_that_runs_through_the_follow_ups():
    # With no follow-up 10 of 100 say something new, with one 50 of 100, whatever the group.
    # Group L gets one follow-up in a quarter of interviews, group H in three quarters.
    rows = rows_for_groups([("L", 0, 270, False), ("L", 0, 30, True), ("L", 1, 50, False), ("L", 1, 50, True),
                            ("H", 0, 90, False), ("H", 0, 10, True), ("H", 1, 150, False), ("H", 1, 150, True)])
    g = ledger.for_whom(rows, ASKED, "school")
    line = next(x for x in g["groups"] if x["name"] == "L")
    assert g["reference"] == "H"
    assert line["gap"]["d"] == pytest.approx(0.2 - 0.4)
    assert line["same"]["d"] == pytest.approx(0, abs=1e-9)
    assert line["reading"] == "follow"


def test_a_gap_that_follow_ups_do_not_explain():
    rows = rows_for_groups([("L", 1, 180, False), ("L", 1, 20, True), ("H", 1, 120, False), ("H", 1, 80, True)])
    line = next(x for x in ledger.for_whom(rows, ASKED, "school")["groups"] if x["name"] != "H")
    assert line["same"]["d"] == pytest.approx(-0.3)
    assert line["reading"] == "stands"


def test_no_gap():
    rows = rows_for_groups([("L", 1, 120, False), ("L", 1, 80, True), ("H", 1, 120, False), ("H", 1, 80, True)])
    assert [x["reading"] for x in ledger.for_whom(rows, ASKED, "school")["groups"]] == ["reference", "none"]


def test_a_few_prompted_mentions_do_not_make_it_the_interviewers_words():
    # 9 percent counted clears the bar of 6.2 for n = 1199. Without the prompted ones 6 percent is left and fails,
    # but the prompted 3 percent would not clear it either, so the blame is not settled
    r = arms([(9, "prompted", False), (18, "own", False), (273, None, False)],
             [(9, "prompted", False), (18, "own", False), (273, None, False)])
    assert r["steps"]["all"]["pass"] and not r["steps"]["own"]["pass"]
    assert r["verdict"] == "open"


@pytest.mark.parametrize("asked", [True, False])
def test_a_reason_hardly_anyone_raises_is_not_called_known_to_the_survey(asked):
    r = arms([(1, "own", False), (299, None, False)], [(1, "own", False), (299, None, True)],
             reasons=[Reason("x", "Reason X", asked, ("xx",))])
    assert r["verdict"] == "rare"
    assert "also tick it" not in r["why"]
