"""The hard rule, checked on every pair of the page's own run, and the range."""

import numpy as np
import pytest

from birthcheck import build, check, compare, tables


@pytest.mark.parametrize("definition", tables.DEFINITIONS)
def test_every_pair_keeps_the_same_week_rule(frames, definition):
    table = frames[0][definition]
    for plan in "ABC":
        f = table[table["plan"] == plan].reset_index(drop=True)
        at = compare.features(f)
        score, caliper = compare.join_score(f, at)
        found = compare.pair(f, score, caliper, check.SEED)
        assert len(found.pairs) > 100
        used = set()
        for p in found.pairs:
            member, other = f.iloc[p.member], f.iloc[p.other]
            day = member["member_day"]
            assert day // 7 == p.week and compare.FIRST_WEEK <= p.week <= compare.LAST_WEEK
            assert not other["member_day"] <= day, "a member already cannot stand in"
            assert not other["end_day"] <= day, "a mother who has given birth cannot stand in"
            assert other["cover_from"] <= day <= other["cover_to"]
            assert (member[list(compare.EXACT)] == other[list(compare.EXACT)]).all()
            column = p.week - compare.FIRST_WEEK
            assert abs(score[p.member, column] - score[p.other, column]) <= caliper
            assert (p.week, p.other) not in used, "one stand-in serves one member a week"
            used.add((p.week, p.other))
        later = [p for p in found.pairs if f["member_day"].iat[p.other] > f["member_day"].iat[p.member]]
        assert later, "mothers who join later stand in for earlier weeks"


def test_the_definition_moves_the_members_for_all_plans_at_once(frames):
    members = {how: f.groupby("plan")["member_day"].count() for how, f in frames[0].items()}
    assert (members["signup"] > members["first_talk"]).all()
    assert (members["first_talk"] > members["third_talk"]).all()


def test_no_pregnancy_is_counted_twice(frames):
    f = frames[0]["first_talk"]
    births = f[f["outcome"] != "not known"]
    assert not births.duplicated(["person_id", "end_date"]).any()
    assert f.groupby("person_id")["plan"].nunique().max() == 2  # the mothers who changed plans


def test_a_mother_used_many_times_widens_the_range(frames):
    f = frames[0]["first_talk"]
    f = f[f["outcome"] == "birth"].head(400).reset_index(drop=True)
    spread = [compare.Pair(20, i, 200 + i) for i in range(200)]
    # The same ten mothers stand in again and again: 200 rows, but not 200 mothers.
    repeated = [compare.Pair(20, i, 200 + i % 10) for i in range(200)]
    early = np.where(np.arange(400) % 7 == 0, 30.0, 39.0)
    early[200:210] = [30, 39, 39, 39, 39, 30, 39, 39, 39, 39]
    f["end_week"] = early
    assert compare.difference(f, repeated)["se"] > compare.difference(f, spread)["se"]


def test_a_held_sentence_takes_the_figure_back_and_quotes_none_from_unlike_groups():
    r = {"low": -6.7, "high": 2.0, "diff": -2.3, "worst": ("diab", 0.16)}
    unlike = build._sentence("C", "hold", r, 236, 2300)
    assert unlike.startswith("We are withdrawing our last figure for plan C") and "6.7" not in unlike
    gone = build._sentence("B", "hold", {**r, "worst": ("diab", 0.02)}, 236, 2300)
    assert gone.startswith("We are withdrawing our last figure for plan B") and "6.7 fewer" in gone
