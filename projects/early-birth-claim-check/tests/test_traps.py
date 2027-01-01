"""The traps, written before the check. The ones about the tables are dbt unit tests in SQL."""

import numpy as np
import pandas as pd

from birthcheck import compare, tables


def test_dbt_unit_tests_hold_the_table_traps(tmp_path):
    tables.unit_tests(tmp_path)


def mother(name, member_week=None, birth_week=39, **more):
    row = {
        "person_id": name,
        "member_day": np.nan if member_week is None else member_week * 7 + 2,
        "cover_from": 0,
        "cover_to": 600,
        "end_day": birth_week * 7 + 3,
        "end_week": birth_week,
        "outcome": "birth",
        "cost": 10_000.0,
        "bills_complete": True,
        "age": 28,
        "distance": 10.0,
        "earlier": 1,
        "earlier_early": 0,
        "twins": 0,
        "bp_day": np.inf,
        "diab_day": np.inf,
        "er_days": (),
    }
    row.update(more)
    return row


def frame(*rows):
    return pd.DataFrame(rows)


def test_a_later_joiner_stands_in_the_comparison_for_an_earlier_week():
    f = frame(mother("early", member_week=12), mother("later", member_week=30))
    pairs = compare.pair(f, score=np.zeros((2, compare.N_WEEKS)), caliper=1.0, seed=1)
    assert [(p.week, p.member, p.other) for p in pairs.pairs] == [(12, 0, 1)]


def test_a_mother_already_born_or_already_a_member_cannot_stand_in():
    f = frame(mother("joins", member_week=34), mother("born30", birth_week=30), mother("in", member_week=20))
    pairs = compare.pair(f, score=np.zeros((3, compare.N_WEEKS)), caliper=1.0, seed=1)
    assert not [p for p in pairs.pairs if p.member == 0]
    assert (34, 0) in pairs.unmatched


def test_only_the_same_history_and_twins_answer_may_be_paired():
    f = frame(mother("a", member_week=20), mother("b", earlier_early=1), mother("c", twins=1))
    pairs = compare.pair(f, score=np.zeros((3, compare.N_WEEKS)), caliper=1.0, seed=1)
    assert pairs.pairs == [] and pairs.unmatched == [(20, 0)]


def test_a_mother_who_left_is_counted_on_both_sides_and_enters_no_rate():
    left = {"end_day": np.nan, "end_week": np.nan, "outcome": "not known", "cover_to": 300, "cost": np.nan}
    f = frame(mother("m1", member_week=20, **left), mother("n1"), mother("m2", member_week=21), mother("n2", **left))
    got = compare.tally(f, [compare.Pair(20, 0, 1), compare.Pair(21, 2, 3)])
    assert got["not_known"] == {"members": 1, "others": 1}
    assert got["births"] == {"members": 1, "others": 1}


def test_a_pregnancy_ending_before_week_20_has_its_own_figure_and_is_never_an_early_birth():
    lost = {"birth_week": 15, "outcome": "ended before week 20"}
    f = frame(mother("m1", member_week=10, **lost), mother("n1", birth_week=35), mother("m2", member_week=10),
              mother("n2", **lost))
    got = compare.tally(f, [compare.Pair(10, 0, 1), compare.Pair(10, 2, 3)])
    assert got["ended_before_20"] == {"members": 1, "others": 1}
    assert got["early"] == {"members": 0, "others": 1}
    assert got["births"] == {"members": 1, "others": 1}


def test_births_still_being_billed_leave_the_cost_on_both_sides_but_not_the_births():
    f = frame(mother("m1", member_week=20, bills_complete=False, cost=500_000.0), mother("n1"),
              mother("m2", member_week=20), mother("n2", bills_complete=False, cost=500_000.0))
    got = compare.tally(f, [compare.Pair(20, 0, 1), compare.Pair(20, 2, 3)])
    assert got["births"] == {"members": 2, "others": 2}
    cost = compare.cost_difference(f, [compare.Pair(20, 0, 1), compare.Pair(20, 2, 3)], fee=1000, seed=1)
    assert cost["members"] == 11_000 and cost["others"] == 10_000


def test_features_are_those_known_before_the_week():
    f = frame(mother("a", bp_day=20 * 7, er_days=(25 * 7,)))
    at = compare.features(f)
    assert at["bp"][0, 20 - compare.FIRST_WEEK] == 0 and at["bp"][0, 21 - compare.FIRST_WEEK] == 1
    assert at["er"][0, 25 - compare.FIRST_WEEK] == 0 and at["er"][0, 26 - compare.FIRST_WEEK] == 1


def test_a_feature_left_apart_holds_the_report_whatever_the_result():
    from birthcheck import report

    verdict = report.verdict(low=-4.0, high=-1.0, claim=-3.0, worst_gap=0.11)
    assert verdict == "hold" and report.verdict(-4.0, -1.0, -3.0, 0.09) == "send"
    assert report.verdict(-1.0, 1.0, -4.0, 0.02) == "hold"
    assert report.verdict(-5.0, 1.5, -3.0, 0.02) == "early"
    assert report.verdict(0.5, 2.0, -3.0, 0.02) == "hold"
