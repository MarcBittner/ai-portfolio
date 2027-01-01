"""The traps, written before the rules."""

from heldreading import pairs, rules
from heldreading.records import Record


def rec(source="practice", number="1", taken="2026-12-18T09:40:00-05:00", systolic=128, diastolic=82, **kw):
    return Record(source, number, taken, systolic, diastolic, **kw)


def out(**kw):
    return rec(**{"source": "outside", "number": "9", "taken": "2026-12-18T14:40:00Z", **kw})


def answer(a, b):
    return rules.decide(a, b).answer


def test_disputed_reading_is_held_and_both_numbers_stay():
    decision = rules.decide(rec(), out(systolic=182))
    assert decision.answer == pairs.DISAGREE
    assert "disagree" in decision.rule


def test_utc_is_not_five_hours_apart():
    assert answer(rec(), out()) == pairs.SAME


def test_utc_on_the_next_day_is_the_same_reading():
    assert answer(rec(taken="2026-12-18T20:30:00-05:00"), out(taken="2026-12-19T01:30:00Z")) == pairs.SAME


def test_kilopascal_is_converted():
    assert answer(rec(), out(systolic=17.1, diastolic=10.9, unit="kPa")) == pairs.SAME


def test_exchanged_numbers_are_held():
    decision = rules.decide(rec(), out(systolic=82, diastolic=128))
    assert decision.answer == pairs.DISAGREE
    assert "exchanged" in decision.rule


def test_five_minutes_apart_are_two_readings():
    first = rec(systolic=148, diastolic=92)
    second = rec(number="2", taken="2026-12-18T09:45:00-05:00", systolic=138, diastolic=88)
    assert answer(first, second) == pairs.TWO


def test_equal_values_on_other_days_are_two_readings():
    assert answer(rec(), rec(number="2", taken="2026-12-19T09:40:00-05:00")) == pairs.TWO


def test_day_only_with_other_numbers_goes_to_a_person():
    assert answer(rec(), out(taken="2026-12-18", systolic=160)) == pairs.DISAGREE


def test_correction_wins_in_either_order_of_arrival():
    first, fixed = rec(), rec(systolic=138, version=2, status="corrected")
    for a, b in ((first, fixed), (fixed, first)):
        decision = rules.decide(a, b)
        assert decision.answer == pairs.NEWER
        assert decision.keeps == fixed


def test_withdrawn_version_leaves_no_value():
    gone = rec(version=2, status="entered-in-error")
    assert rules.current([rec(), gone]) == []


def test_same_outside_record_under_two_numbers():
    assert answer(out(), out(number="10")) == pairs.SAME


def test_calibration_on_the_first_200_gives_the_constants_in_use():
    made = [p for _, p in pairs.generate()]
    assert rules.calibrate(made[: pairs.SETTING_PAIRS]) == (rules.GAP_MINUTES, rules.ROUNDING_MMHG)


def test_count_shows_both_errors_and_something_still_fools_the_rules():
    made = [p for _, p in pairs.generate()]
    assert len(made) == 300
    score = rules.evaluate(made[pairs.SETTING_PAIRS :])
    assert score.disagreements + score.harmless == 100
    assert 0 < score.slipped < score.disagreements
    assert 0 < score.asked_needlessly < score.harmless
