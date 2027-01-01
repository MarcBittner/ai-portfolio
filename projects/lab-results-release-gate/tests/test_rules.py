import dataclasses

import pytest

from labgate import files, generator, rules, units

LIMITS = rules.Limits(control_sds=3.0, repeat_sds=3.0)


def verdicts(delivery):
    contracts = files.contracts()
    return {t: rules.judge(f, contracts[t], LIMITS) for t, f in delivery.feeds.items()}


def one(kind, test="binding", seed=0):
    import random

    return generator._feed(random.Random(seed), test, kind, 7)


def judge(feed):
    return rules.judge(feed, files.contracts()[feed.test], LIMITS)


@pytest.mark.parametrize("spelling", generator.MICRO_SPELLINGS)
def test_four_spellings_of_micromolar_mean_the_same(spelling):
    assert units.to_molar(1.0, units.ucum(spelling)) == pytest.approx(1e-6)


def test_both_micro_characters_are_different_and_both_read():
    assert units.ucum("\u00b5M") == units.ucum("\u03bcM") == "umol/L"


def test_unknown_spelling_is_not_guessed():
    feed = one("clean")
    feed.rows[3].unit = "nanos"
    assert judge(feed).verdict == "person"


def test_label_and_values_changed_together_is_converted_and_used():
    found = judge(one("label_and_values"))
    assert found.verdict == "use" and found.converted


def test_values_changed_under_an_old_label_is_stopped_with_the_factor():
    feed = one("values_only")
    before = [dataclasses.replace(r) for r in feed.rows]
    found = judge(feed)
    assert (found.verdict, found.reason, found.factor) == ("stop", "unit", 1000)
    assert "micromolar" in found.sentence and "nanomolar" in found.sentence
    assert feed.rows == before  # never repaired


def test_picomolar_values_are_named_as_picomolar():
    found = judge(one("values_only_pico"))
    assert found.verdict == "stop" and "picomolar" in found.sentence


def test_second_half_in_another_unit_is_stopped():
    found = judge(one("second_half"))
    assert (found.verdict, found.reason) == ("stop", "unit")


def test_a_much_stronger_new_series_goes_through():
    found = judge(one("new_series"))
    assert found.verdict == "use" and found.new_series


def test_a_new_control_lot_needs_a_person():
    assert judge(one("new_control_lot")).verdict == "person"


def test_a_missing_control_is_never_use():
    assert judge(one("control_missing")).verdict == "person"


def test_a_missing_control_with_a_unit_jump_is_still_stopped():
    feed = one("values_only")
    feed.rows = [r for r in feed.rows if not r.control]
    assert judge(feed).verdict == "stop"


def test_drift_by_three_is_not_used():
    assert judge(one("drift")).verdict == "person"


def test_concentration_by_weight_is_stopped_not_converted():
    found = judge(one("by_weight"))
    assert (found.verdict, found.reason) == ("stop", "weight")
    assert "molecular weight" in found.question


def test_the_same_results_twice_are_stopped():
    found = judge(one("sent_twice"))
    assert (found.verdict, found.reason) == ("stop", "twice")


def test_the_allowed_movement_differs_by_test():
    contracts = files.contracts()
    limits = {t: rules.judge(one("clean", t), contracts[t], LIMITS).allowed for t in generator.TESTS}
    assert limits["liver"] > limits["binding"]


def test_the_prepared_morning_stops_two_of_six():
    found = verdicts(generator.prepared("changed-units"))
    assert {t for t, f in found.items() if f.verdict != "use"} == {"selectivity", "liver"}
    assert all(found[t].verdict == "stop" for t in ("selectivity", "liver"))


@pytest.mark.parametrize(
    "key,expected",
    [
        ("relabelled", {}),
        ("new-series", {}),
        ("control-doubts", {"binding": "person", "heart": "person"}),
        ("half-and-weight", {"growth-b": "stop", "liver": "stop"}),
    ],
)
def test_the_other_prepared_deliveries(key, expected):
    found = verdicts(generator.prepared(key))
    assert {t: f.verdict for t, f in found.items() if f.verdict != "use"} == expected
