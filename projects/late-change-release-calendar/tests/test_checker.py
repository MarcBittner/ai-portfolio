from dataclasses import replace
from datetime import timedelta
from pathlib import Path

from relcal.checker import check
from relcal.planner import plan


def broken(sample, key, **changes):
    late = sample.late(2)
    result = plan(late)
    result.placements[key] = replace(result.placements[key], **changes)
    return " ".join(check(late, result))


def test_two_releases_on_the_test_system_are_caught(sample):
    other = plan(sample.late(2)).placements["ELG-80"]
    assert "two releases" in broken(sample, "RPT-31", start=other.start, end=other.end)


def test_testing_before_the_waited_for_change_is_live_is_caught(sample):
    assert "before" in broken(sample, "CLM-72", start=sample.today + timedelta(days=30))


def test_a_night_outside_the_window_is_caught(sample):
    assert "window" in broken(sample, "ELG-80", go=sample.release("ELG-80").old_date + timedelta(days=22))


def test_a_night_in_a_freeze_is_caught(sample):
    assert "freeze" in broken(sample, "ELG-80", go=sample.release("ELG-80").old_date + timedelta(days=14))


def test_a_missing_release_is_caught(sample):
    result = plan(sample)
    del result.placements["RPT-31"]
    assert check(sample, result)


def test_the_checker_shares_no_code_with_the_planner():
    source = (Path(__file__).parents[1] / "src/relcal/checker.py").read_text()
    assert "import" not in source.replace("from datetime import timedelta", "")
