import pytest

from sleepprogram.program import rules


def test_window_tightens_holds_widens_and_respects_the_floor():
    assert rules.window_advice([(400, 300)] * 7, 390).window_minutes == 375
    assert rules.window_advice([(400, 350)] * 7, 390).window_minutes == 390
    assert rules.window_advice([(400, 380)] * 7, 390).window_minutes == 405
    assert rules.window_advice([(400, 200)] * 7, rules.MIN_WINDOW).window_minutes == rules.MIN_WINDOW


def test_window_waits_for_enough_nights():
    advice = rules.window_advice([(400, 200)] * 4, 390)
    assert (advice.change, advice.window_minutes) == (0, 390)


def test_insomnia_scoring_and_outcomes():
    assert rules.isi_score([4] * 7) == 28
    assert rules.severity(15) == "Moderate"
    assert rules.outcome(19, 7, 4) == "Remission"
    assert rules.outcome(22, 14, 4) == "Responded"
    assert rules.outcome(22, 15, 4) == "Not yet"
    assert rules.outcome(22, 22, 1) == "Too early"


@pytest.mark.parametrize("answers", [[1] * 6, [5] + [0] * 6, [-1] * 7])
def test_bad_answers_are_rejected(answers):
    with pytest.raises(rules.Rejected):
        rules.isi_score(answers)


def test_impossible_night_is_rejected():
    with pytest.raises(rules.Rejected):
        rules.check_night(400, 420)


def test_bedtime_wraps_past_midnight():
    assert rules.bedtime("06:30", 390) == "00:00"
    assert rules.bedtime("06:30", 420) == "23:30"
