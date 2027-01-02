import pytest

from meaningcheck.engine import Shop, combine

SHOP = Shop.load()
STEPS = range(0, 101, 10)


def test_normalisation_as_documented():
    kw = {"a": 4.0, "b": 2.0}
    mean = {"b": 0.9, "c": 0.1}
    got = combine(kw, mean, 0.5)
    assert got["a"] == pytest.approx(0.5)
    assert got["b"] == pytest.approx(0.5 * 0.001 + 0.5)
    assert got["c"] == pytest.approx(0.5 * 0.001)
    assert combine({"a": 3.0}, {}, 0.5)["a"] == pytest.approx(0.5)


def test_meaning_zero_is_todays_ranking():
    for s in SHOP.searches:
        r = SHOP.rank(s["query"], {"meaning": 0})
        assert r["both"] == r["keyword"]


@pytest.mark.parametrize("weight", [10, 50, 100])
def test_every_gap_splits_into_parts_that_add_up(weight):
    for s in SHOP.searches:
        r = SHOP.rank(s["query"], {"meaning": weight})
        shown = sorted(set(r["keyword"] + r["meaning"] + r["both"]))
        for a in shown:
            for b in shown:
                gap = r["scores"].get(a, 0.0) - r["scores"].get(b, 0.0)
                parts = SHOP.split(r, a, b)
                assert sum(p["value"] for p in parts) == pytest.approx(gap, abs=1e-6)
