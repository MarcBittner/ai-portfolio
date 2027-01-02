"""No leak: who is in which set, what either method is fitted on, and what it may see."""

import numpy as np
import pytest

from lookfinder import count, world


@pytest.fixture(scope="module")
def sets():
    return world.build()


def test_sizes(sets):
    assert {k: len(v) for k, v in sets.items()} == dict(world.SETS)


def test_a_person_is_in_one_set_only(sets):
    people = {name: {v["person"] for v in visitors} for name, visitors in sets.items()}
    names = list(people)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            assert not people[a] & people[b], (a, b)


def test_no_page_from_the_week_asked_about(sets):
    for visitors in sets.values():
        assert max(day for v in visitors for day, _ in v["views"]) <= world.DAYS


def test_word_weights_come_from_training_visitors_only(sets):
    idf = count.fit_idf(sets["train"])
    assert np.array_equal(idf, count.fit_idf(sets["train"]))
    assert not np.array_equal(idf, count.fit_idf(sets["train"] + sets["find"]))
    from looktrain import prepare

    assert np.array_equal(prepare.page_data(sets)["idf"], idf)


def test_what_a_visitor_did_never_reaches_a_vector_or_a_training_batch(sets):
    from looktrain import samples

    flipped = [{**v, "did": v["did"] ^ 0xFFF} for v in sets["train"][:200]]
    idf = count.fit_idf(sets["train"])
    assert np.array_equal(count.matrix(sets["train"][:200], idf), count.matrix(flipped, idf))
    a = samples.batch(sets["train"][:200], np.random.default_rng(1))
    b = samples.batch(flipped, np.random.default_rng(1))
    assert all(np.array_equal(x, y) for x, y in zip(a, b))


def test_a_training_pair_is_the_past_and_the_week_that_follows(sets):
    from looktrain import samples

    rng = np.random.default_rng(2)
    for v in sets["train"][:300]:
        past, following, cut = samples.pair(v["views"], rng)
        if past is None:
            continue
        assert past and following
        assert max(d for d, _ in past) <= cut < min(d for d, _ in following)
        assert max(d for d, _ in following) <= cut + 7 <= world.DAYS
