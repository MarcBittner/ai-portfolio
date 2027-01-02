"""The count, the comparison that says "no real difference", the rule, and the frozen generator."""

import hashlib
from pathlib import Path

import numpy as np

from lookfinder import count, engine, score, world
from looktrain import evaluate, prepare

IDF = np.ones(count.SIZE)


def test_newer_pages_count_more():
    old, new = 0, 100
    v = count.vector([(1, old), (42, new)], IDF)
    assert v[new] > v[old]


def test_the_same_pages_in_another_order_are_another_visitor():
    assert not np.allclose(count.vector([(1, 0), (42, 100)], IDF), count.vector([(1, 100), (42, 0)], IDF))


def test_a_range_that_includes_zero_is_no_real_difference():
    hits = np.array([5, 5, 5, 5] * 20)
    noise = np.array([1, -1, 1, -1] * 20)
    assert evaluate.compare(hits, np.stack([hits + noise]), hits)["verdict"] == "same"
    assert evaluate.compare(hits, np.stack([hits + 1]), hits)["verdict"] == "model"
    assert evaluate.compare(hits, np.stack([hits - 1]), hits)["verdict"] == "count"


def test_the_rule_takes_the_model_only_from_where_it_helps():
    r = {
        "pages": np.array([2, 3, 20, 30, 2, 20]),
        "rare": np.array([False, False, False, False, True, True]),
        "count": np.array([6, 6, 4, 4, 7, 7]),
        "model": np.array([3, 3, 8, 8, 2, 2]),
    }
    starts = evaluate.choose_rule(r)
    assert starts["rare"] is None
    assert 3 < starts["common"] <= 20
    ruled = evaluate.apply_rule(starts, r["pages"], r["rare"], r["count"], r["model"])
    assert ruled.tolist() == [6, 6, 8, 8, 7, 7]


def test_at_random_is_the_share_of_candidates_who_did_the_same():
    assert score.at_random(np.array([1]), np.array([1, 2, 0, 3])).tolist() == [5.0]


def test_the_generator_is_the_one_the_results_were_made_with():
    e = engine.Engine()
    assert e.results["generator_sha256"] == hashlib.sha256(Path(world.__file__).read_bytes()).hexdigest()


def test_the_page_data_is_what_the_generator_gives():
    made = prepare.page_data(world.build())
    with np.load(prepare.DATA / "visitors.npz", allow_pickle=False) as f:
        assert sorted(f.files) == sorted(made)
        assert all(np.array_equal(f[k], made[k]) for k in made)
