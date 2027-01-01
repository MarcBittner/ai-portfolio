import numpy as np
import pytest

from signoff import features, plant, release
from signoff.judge import Policy, SiteSetting, judge

SETTINGS = {s.name: SiteSetting(0.5, s.false_stop_cost, s.missed_wafer_cost) for s in plant.SITES}


def verdicts(split, build, settings=SETTINGS):
    out = judge(release.scored(split, build), settings, Policy(), release.RELEASE_LEVEL)
    return {s["site"]: (s["verdict"], s["blocked_by"]) for s in out["sites"]}


def one_trace(values):
    return np.array([[values] * 4], dtype=float)


def test_both_calculations_match_numbers_worked_out_by_hand():
    # Ten 1s then ten 3s: mean 2, spread 1, last seven minus first seven 2, farthest from the mean 1.
    trace = one_trace([1] * 10 + [3] * 10)
    for got in (features.notebook(trace), features.product(trace, "rc1"), features.product(trace, "rc3")):
        assert got[0, 0] == pytest.approx([2, 1, 2, 1])


def test_each_build_treats_a_missing_sample_its_own_way():
    # First sample missing, the other nineteen are 10. Sensor 0 rests at 0 before the step.
    trace = one_trace([np.nan] + [10] * 19)
    assert features.notebook(trace)[0, 0, 0] == 10
    assert features.product(trace, "rc1")[0, 1, 0] == pytest.approx(9.5)
    assert features.product(trace, "rc2")[0, 0, 0] == pytest.approx(9.5)  # repeats the 0 from the step before
    assert features.product(trace, "rc2")[0, 1, 0] == pytest.approx(11)  # pressure rests at 30
    assert features.product(trace, "rc3")[0, 0] == pytest.approx([10, 0, 0, 0])


def test_the_last_build_agrees_with_the_notebook_on_all_sample_wafers():
    _, traces, raw, _ = release.plant_data()
    assert np.abs(features.product(traces, "rc3") - raw).max() < 1e-3
    d = release.scored("lots", "rc3")
    assert ((d["product_score"] >= 0.5) == (d["notebook_score"] >= 0.5)).all()


def test_random_wafers_flatter_the_model_and_leave_no_evidence():
    assert release.train("wafers")[2]["pct"] - release.train("lots")[2]["pct"] >= 10
    v = verdicts("wafers", "rc1")
    assert [v[s] for s in ("Northfield", "Kestrel Bay", "Harrow Point")] == [("beside", "evidence")] * 3
    assert v["Lindmoor"] == ("hold", "same_answer")


def test_no_lot_is_on_both_sides_when_lots_are_kept_apart():
    d = release.scored("lots", "rc1")
    trained = set(d.loc[d["in_training"], "lot"])
    assert trained and not trained & set(d.loc[~d["in_training"], "lot"])


def test_the_path_from_nothing_proven_to_two_sites_live():
    assert verdicts("lots", "rc1") == {
        "Northfield": ("go_live", None), "Kestrel Bay": ("beside", "evidence"),
        "Harrow Point": ("hold", "misses"), "Lindmoor": ("hold", "same_answer")}
    assert verdicts("lots", "rc2")["Lindmoor"] == ("hold", "same_answer")
    assert verdicts("lots", "rc3")["Lindmoor"] == ("go_live", None)
    tuned = SETTINGS | {"Harrow Point": SiteSetting(0.2, 900, 300)}
    assert verdicts("lots", "rc3", tuned)["Harrow Point"] == ("beside", "level")


def test_training_again_gives_the_same_scores():
    first = release.scored("lots", "rc3")["notebook_score"].to_numpy()
    release.train.cache_clear()
    release.scored.cache_clear()
    assert (release.scored("lots", "rc3")["notebook_score"].to_numpy() == first).all()
