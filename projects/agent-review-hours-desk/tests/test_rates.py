"""Rates worked out by hand. Each rate adds one hit and one miss, so a short record cannot look perfect."""
from datetime import date

import pytest

from reviewhours.rates import Evidence, evidence, misses_after_pass, needed_catches, rate
from reviewhours.tables import Review, TestRow

TODAY = date(2027, 1, 11)


def review(area="Web", version="4", agent="pass", person="approve", minutes=60, planned=60, shipped=date(2026, 11, 2), defect=False):
    return Review("S", area, version, agent, person, minutes, planned, shipped, defect)


def test_a_rate_adds_one_hit_and_one_miss():
    assert rate(0, 0) == 0.5
    assert rate(0, 4) == pytest.approx(1 / 6)
    assert rate(9, 9) == pytest.approx(10 / 11)


def test_share_of_passed_changes_that_still_hide_a_defect():
    # Of 100 changes 20 have a defect. The agent misses a quarter: 5. It passes the 80 clean ones and those 5.
    assert misses_after_pass(0.20, 0.25) == pytest.approx(5 / 85)


def test_a_new_version_starts_without_a_record_but_the_work_keeps_its_own():
    rows = [review(defect=True, agent="flag", person="none")] * 4 + [review()] * 4
    old, new = (evidence(rows, [], ["Web"], v, TODAY) for v in ("4", "5"))
    assert (old.caught["Web"], old.missed["Web"]) == (4, 0)
    assert (new.caught["Web"], new.missed["Web"]) == (0, 0)
    assert old.miss_rate("Web") == pytest.approx(1 / 6) and new.miss_rate("Web") == 0.5
    assert old.defect_rate("Web") == new.defect_rate("Web") == pytest.approx(5 / 10)


def test_test_rows_count_only_for_the_version_they_were_run_on():
    e = evidence([], [TestRow("5", "Web", 5, 1, 0), TestRow("4", "Web", 0, 6, 0)], ["Web"], "5", TODAY)
    assert e.miss_rate("Web") == pytest.approx(2 / 8)


def test_what_shipped_less_than_four_weeks_ago_proves_nothing_yet():
    young = review(shipped=date(2026, 12, 15))
    exactly = review(shipped=date(2026, 12, 14))
    e = evidence([young, exactly], [], ["Web"], "4", TODAY)
    assert (e.stories["Web"], e.young) == (1, 1)


def test_a_person_in_a_hurry_has_a_record_of_their_own():
    rows = ([review(defect=True, person="send back")] * 4 + [review(defect=True)]            # an hour of an hour
            + [review(defect=True, minutes=29)] * 3 + [review(defect=True, minutes=30, person="send back")])
    e = evidence(rows, [], ["Web"], "4", TODAY)
    assert (e.full_caught, e.full_missed) == (5, 1)       # half of the planned time still counts as a full review
    assert (e.quick_caught, e.quick_missed) == (0, 3)
    assert e.catch_rate(quick=False) == pytest.approx(6 / 8)
    assert e.catch_rate(quick=True) == pytest.approx(1 / 5)
    assert e.quick_pace == pytest.approx(29 / 60) and e.full_pace == pytest.approx((5 + 0.5) / 6)


def test_a_defect_that_nobody_reviewed_counts_against_the_agent_only():
    e = evidence([review(defect=True, person="none", minutes=0)], [], ["Web"], "4", TODAY)
    assert e.missed["Web"] == 1
    assert (e.full_missed, e.quick_missed) == (0, 0)


def test_flags_that_were_wrong_are_not_defects():
    e = evidence([review(agent="flag", person="approve"), review(agent="flag", person="send back", defect=True)], [], ["Web"], "4", TODAY)
    assert (e.flags_right, e.flags_wrong, e.caught["Web"], e.missed["Web"]) == (1, 1, 1, 0)


def test_how_many_known_bugs_in_a_row_would_be_enough():
    # Defect rate 0.5. After n catches the miss rate is 1/(n+2) and the hidden share is 0.5m / (0.5 + 0.5m) = 1/(n+3).
    e = Evidence(stories={"Web": 2}, defects={"Web": 1}, caught={"Web": 0}, missed={"Web": 0})
    assert needed_catches(e, "Web", cost=1, limit=0.1) == 7
    assert needed_catches(e, "Web", cost=0.1, limit=0.1) == 0
    assert needed_catches(e, "Web", cost=1, limit=0) is None
