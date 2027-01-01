import pytest

from labgate import count, generator


@pytest.fixture(scope="module")
def result():
    return count.count()


def test_the_count_is_the_same_when_run_again(result):
    assert count.count() == result


def test_limits_come_from_the_first_thirty_only(result):
    past = generator.past_deliveries()
    assert result["limits"] == count.calibrate(past[:30]).__dict__


def test_both_kinds_of_error_are_shown_for_both_sets(result):
    for name, decisions in (("held_out", 180), ("all", 360)):
        checks = result["checks"][name]
        assert checks["decisions"] == decisions
        assert set(checks) >= {"wrong_let_through", "good_stopped", "to_a_person"}


def test_something_still_fools_the_checks_and_is_named(result):
    assert result["checks"]["all"]["wrong_let_through"] > 0
    assert "only the rows of never-measured compounds changed unit" in result["fooled_by"]


def test_no_choice_wins_on_everything(result):
    assert result["winner"] is None
    whole, failed, warn = (result["policies"][k] for k in ("whole", "failed", "warn"))
    assert whole["wrong_reached"] <= failed["wrong_reached"] < warn["wrong_reached"]
    assert warn["good_held"] == 0 < failed["good_held"] < whole["good_held"]
    assert warn["days_waited"] == 0 < failed["days_waited"] < whole["days_waited"]


def test_a_choice_that_another_one_beats_is_reported(result):
    # On these deliveries the whole-delivery hold catches nothing extra. That is reported, not tuned away.
    assert result["beaten"] == [["failed", "whole"]]
