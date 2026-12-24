"""Costs worked out by hand on stages small enough to do on paper. Every column here is 1 GB for each billion rows and byte."""
import numpy as np
import pytest

from hashkey.model import DISTRIBUTIONS, Design, Edge, Query
from hashkey.planner import Stage, Stats, plan

EVEN = np.full(DISTRIBUTIONS, 1 / DISTRIBUTIONS)
HOT = np.full(DISTRIBUTIONS, 0.8 / DISTRIBUTIONS)
HOT[7] += 0.2  # one key holds a fifth of the rows


def stage(rows, width, **hists):
    return Stage(rows, width, {tuple(k.split("__")): h * rows for k, h in hists.items()})


def two_tables(a_type="BIGINT", b_type="BIGINT", a_hist=EVEN, groups=10, group_class=None):
    """a: 6 billion rows of 10 bytes (60 GB). b: 0.6 billion rows of 10 bytes (6 GB). Joined on k: 6 billion rows of 20 bytes."""
    q = Query("q", 1, "", tables=["a", "b"], aliases=["a", "b"], edges=[Edge(0, 1, "k", "k")], aggregates=True)
    types = sorted({a_type, b_type, "BIGINT"})
    ha = {("k", t): a_hist * 6e9 for t in types} | {("x", "INT"): EVEN * 6e9}
    hb = {("k", t): EVEN * 6e8 for t in types}
    hj = {("k", t): a_hist * 6e9 for t in types} | {("x", "INT"): EVEN * 6e9}
    return Stats(
        query=q,
        classes={(0, "k"): "k", (1, "k"): "k", (0, "x"): "x"},
        types={(0, "k"): a_type, (1, "k"): b_type, (0, "x"): "INT"},
        base=[Stage(6e9, 10, ha), Stage(6e8, 10, hb)],
        stages={1: Stage(6e9, 10, ha), 2: Stage(6e8, 10, hb), 3: Stage(6e9, 20, hj)},
        group_classes={group_class} if group_class else set(),
        groups=groups,
    )


HASH_K, HASH_X, RR, COPY = Design("HASH", "k"), Design("HASH", "x"), Design("ROUND_ROBIN"), Design("REPLICATE")


def test_two_tables_on_the_join_key_move_nothing_but_the_totals():
    p = plan(two_tables(), {"a": HASH_K, "b": HASH_K}, 1)
    # Read 60/60 + 6/60, then the joined rows 120/60.
    assert p.read == pytest.approx(1 + 0.1 + 2)
    assert p.moved == pytest.approx(0, abs=1e-4)
    assert [s.kind for s in p.steps if s.kind != "Read"] == ["Join in place", "PartitionMove"]


def test_the_small_side_is_shuffled_when_only_the_large_one_is_on_the_key():
    p = plan(two_tables(), {"a": HASH_K, "b": RR}, 1)
    # 6 GB arrive evenly: 0.1 GB at each distribution. A broadcast would bring all 6 GB to each.
    assert p.moved == pytest.approx(0.1, abs=1e-4)
    assert "ShuffleMove" in [s.kind for s in p.steps]


def test_both_sides_move_when_neither_is_on_the_key():
    p = plan(two_tables(), {"a": HASH_X, "b": RR}, 1)
    assert p.moved == pytest.approx(1 + 0.1, abs=1e-4)


def test_broadcast_wins_when_the_other_side_is_much_larger():
    s = two_tables()
    s.base[1] = s.stages[2] = Stage(6e5, 10, {k: v / 1000 for k, v in s.stages[2].hist.items()})
    p = plan(s, {"a": HASH_X, "b": RR}, 1)
    assert p.moved == pytest.approx(0.006, abs=1e-4)
    assert "BroadcastMove" in [x.kind for x in p.steps]


def test_a_copy_on_each_node_moves_nothing_and_is_read_whole():
    p = plan(two_tables(), {"a": HASH_X, "b": COPY}, 1)
    assert p.moved == pytest.approx(0, abs=1e-4)
    assert p.read == pytest.approx(1 + 6 + 2)


def test_a_hot_key_makes_everybody_wait_for_one_distribution():
    p = plan(two_tables(a_hist=HOT), {"a": HASH_K, "b": HASH_K}, 1)
    share = 0.2 + 0.8 / 60
    assert p.read == pytest.approx(60 * share + 0.1 + 120 * share)


def test_a_number_kept_as_text_is_not_in_the_same_place():
    text = two_tables(b_type="VARCHAR(24)")
    p = plan(text, {"a": HASH_K, "b": HASH_K}, 1)
    assert p.moved == pytest.approx(0.1, abs=1e-4)
    fixed = plan(text, {"a": HASH_K, "b": Design("HASH", "k", fixed=True)}, 1)
    assert fixed.moved == pytest.approx(0, abs=1e-4)


def test_moving_can_be_made_dearer_than_reading():
    s, d = two_tables(), {"a": HASH_K, "b": RR}
    assert plan(s, d, 4).cost == pytest.approx(plan(s, d, 1).cost + 3 * plan(s, d, 1).moved)


def test_grouping_by_the_hash_key_needs_no_move():
    p = plan(two_tables(groups=6e8, group_class="k"), {"a": HASH_K, "b": HASH_K}, 1)
    assert p.moved == 0
    # Hashed on x, partial totals would send 0.1 billion rows of 16 bytes each way (1.6 GB). Moving a by k first is 1 GB.
    away = plan(two_tables(groups=6e8, group_class="k"), {"a": HASH_X, "b": COPY}, 1)
    assert away.moved == pytest.approx(1)


def test_counting_distinct_hash_keys_stays_local():
    s = two_tables(groups=6e8)
    s.distinct_classes, s.plain_groups = {"k"}, 10
    assert plan(s, {"a": HASH_K, "b": HASH_K}, 1).moved < 1e-4
    assert plan(s, {"a": HASH_X, "b": COPY}, 1).moved > 0.5


def test_the_kept_side_of_a_left_join_is_never_broadcast():
    s = two_tables()
    s.query.outer = {1: 1}
    s.base[0] = s.stages[1] = Stage(6e4, 10, {k: v / 1e5 for k, v in s.stages[1].hist.items()})
    p = plan(s, {"a": RR, "b": RR}, 1)
    assert not any(x.kind == "BroadcastMove" and x.text.startswith("a ") for x in p.steps)
