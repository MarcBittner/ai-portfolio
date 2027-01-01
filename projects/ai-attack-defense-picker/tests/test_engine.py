import copy
import itertools

import numpy as np
import pytest
from slow import expected_loss

from defpick import generator, model
from defpick.engine import Engine


def toy(items, threats=("t",), today=(), weeks=10):
    return {
        "weeks_available": weeks, "draws": 500, "seed": 3, "close_limit": 0.1, "today": list(today),
        "threats": [{"id": t, "name": t, "per_year": [10, 10], "loss": [1, 1], "never_zero": False}
                    for t in threats],
        "items": items,
    }


def item(name, weeks=2, step=1, kind="a", stops=None, threat="t", **more):
    effect = {"threat": threat, "step": step, "kind": kind, "stops": stops or {"tested": [500000, 1000000]}}
    return {"id": name, "name": name, "weeks": weeks, "effects": [effect], **more}


def test_same_kind_at_same_step_counts_only_the_better_one():
    weak, strong = {"tested": [300000, 1000000]}, {"tested": [600000, 1000000]}
    engine = Engine(toy([item("weak", stops=weak), item("strong", stops=strong)]))
    assert engine.loss({"weak", "strong"}) == pytest.approx(engine.loss({"strong"}))


def test_different_steps_both_help_and_the_second_works_on_what_got_through():
    engine = Engine(toy([item("a", step=1), item("b", step=2)]))
    assert engine.loss(set()) == pytest.approx(10, rel=0.01)
    assert engine.loss({"a"}) == pytest.approx(5, rel=0.01)
    assert engine.loss({"a", "b"}) == pytest.approx(2.5, rel=0.01)


def test_an_item_is_never_chosen_without_the_one_it_needs():
    data = toy([item("log", weeks=6, kind="log", stops={"tested": [1, 100]}),
                item("watch", weeks=6, step=2, needs="log", stops={"tested": [99, 100]})], weeks=11)
    engine = Engine(data)
    assert engine.best() == {"log"}
    data["weeks_available"] = 12
    assert Engine(data).best() == {"log", "watch"}


def test_the_weeks_are_never_passed():
    for number in range(30):
        data = generator.quarter(number)
        engine = Engine(data)
        for chosen in (engine.best(), engine.ranking()):
            assert engine.weeks(chosen) <= data["weeks_available"]
            for row in data["items"]:
                if row["id"] in chosen and row.get("needs"):
                    assert row["needs"] in chosen


def test_a_forced_item_is_in_the_plan_with_what_it_needs():
    engine = Engine(model.load("1"))
    for row in model.load("1")["items"]:
        chosen = engine.best(first=row["id"])
        assert row["id"] in chosen and engine.weeks(chosen) <= 24
        assert not row.get("needs") or row["needs"] in chosen
        assert engine.loss(chosen) >= engine.loss(engine.best()) - 1e-9


def test_a_sellers_figure_counts_for_less_than_the_same_own_test():
    engine = Engine(toy([item("seller", stops={"seller": 95}), item("tested", stops={"tested": [950, 1000]})]))
    assert engine.loss({"tested"}) < engine.loss({"seller"})
    shares = engine.share("seller", engine.data["items"][0]["effects"][0])
    assert shares.min() < 0.05 and 0.9 < shares.max() <= 0.95


def test_a_test_with_more_tries_gives_a_narrower_range():
    engine = Engine(toy([item("few", stops={"tested": [8, 10]}), item("many", stops={"tested": [800, 1000]})]))
    few, many = (engine.share(r["id"], r["effects"][0]) for r in engine.data["items"])
    assert np.std(few) > 3 * np.std(many)


def test_hidden_instructions_never_reach_zero_in_any_mix():
    data = model.load("1")
    for row in data["items"]:
        for effect in row["effects"]:
            effect.update({"stops": {"tested": [1000, 1000]}} if "stops" in effect
                          else {"smaller": {"tested": [10, 10]}})
    engine = Engine(data)
    for threat in ("letter_data", "letter_payout"):
        for mix in range(2 ** len(data["items"])):
            assert engine.threat_loss(threat, engine.ids(mix)) > 0
    assert engine.through("letter_data", {r["id"] for r in data["items"]}).min() >= 0.05


def test_rights_shrink_the_loss_and_a_filter_only_how_often():
    rights = {"id": "r", "name": "r", "weeks": 1,
              "effects": [{"threat": "t", "step": 3, "kind": "rights", "smaller": {"tested": [500000, 1000000]}}]}
    engine = Engine(toy([rights, item("f")]))
    assert engine.through("t", {"r"}).mean() == pytest.approx(1)
    assert engine.loss({"r"}) == pytest.approx(5, rel=0.01)


def test_every_mix_agrees_with_the_slow_second_count():
    for data in (model.load("1"), generator.quarter(0), generator.quarter(1)):
        engine = Engine(data)
        ids = [r["id"] for r in data["items"]]
        mixes = [set(), set(ids)] + [set(c) for c in itertools.islice(itertools.combinations(ids, 4), 0, 300, 61)]
        for chosen in mixes:
            assert engine.loss(chosen) == pytest.approx(expected_loss(engine, data, chosen), rel=1e-9)


def test_best_is_the_lowest_of_every_mix_that_fits():
    data = copy.deepcopy(model.load("1"))
    engine = Engine(data)
    ids = [r["id"] for r in data["items"]]
    needs = {r["id"]: r.get("needs") for r in data["items"]}
    lowest = min(engine.loss(set(c)) for n in range(len(ids) + 1) for c in itertools.combinations(ids, n)
                 if engine.weeks(set(c)) <= 24 and all(needs[i] in (None, *c) for i in c))
    assert engine.loss(engine.best()) == pytest.approx(lowest)


def test_the_plan_never_leaves_more_open_than_the_ranking():
    for number in range(generator.QUARTERS):
        engine = Engine(generator.quarter(number))
        assert engine.loss(engine.best()) <= engine.loss(engine.ranking()) + 1e-9, number


def test_a_file_with_an_impossible_test_result_is_refused():
    data = model.load("1")
    data["items"][0]["effects"][0]["stops"] = {"tested": [5, 4]}
    with pytest.raises(ValueError):
        model.check(data)
