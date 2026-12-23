import numpy as np
import pytest

from forecastgate.data import World, export_rows, quality_checks
from forecastgate.pipeline import FOLDS, Desk, backtest, pipeline_definition, score, train


@pytest.fixture(scope="module")
def released():
    desk = Desk()
    run = desk.run_pipeline("clean")
    desk.approve(run["registered"])
    return desk


def test_broken_export_stops_before_training():
    desk = Desk()
    run = desk.run_pipeline("broken")
    assert [s["status"] for s in run["steps"]] == ["Failed"]
    assert not run["candidates"] and len(desk.versions) == 1
    assert all(not c["passed"] for c in run["checks"])


def test_clean_export_passes_checks():
    world = World()
    assert all(c["passed"] for c in quality_checks(export_rows(world, "clean"), world.days))


def test_backtest_never_trains_on_the_days_it_scores():
    world = World()
    predicted, days = backtest(world, "ridge")
    for fold in range(FOLDS):
        block = days[fold * 14 : fold * 14 + 14]
        model = train(world, "ridge", block[0] - 1)
        assert model.train_end < block[0]
        np.testing.assert_allclose(predicted[:, fold * 14 : fold * 14 + 14], model.predict(world, block))


def test_cost_charges_shortage_and_waste_separately():
    actual = np.full((6, 7), 100.0)
    assert score(actual - 10, actual)["short_units_per_week"] == 420
    assert score(actual + 10, actual)["waste_units_per_week"] == 420
    assert score(actual - 10, actual)["cost_per_week"] > score(actual + 10, actual)["cost_per_week"]


def test_first_release_needs_approval():
    desk = Desk()
    run = desk.run_pipeline("clean")
    assert run["registered"] == 2 and desk.champion.number == 1
    assert desk.version(2).status == "PendingManualApproval"
    with pytest.raises(ValueError):
        desk.approve(1)


def test_gate_holds_when_there_is_nothing_new(released):
    versions = len(released.versions)
    run = released.run_pipeline("clean")
    assert run["registered"] is None and len(released.versions) == versions


def test_steady_weeks_raise_no_alarm(released):
    desk = Desk()
    desk.approve(desk.run_pipeline("clean")["registered"])
    desk.advance(False)
    assert not desk.monitoring()["alarm"]


def test_shift_alarms_and_retraining_wins(released):
    released.advance(True)
    drift = released.monitoring()
    assert drift["alarm"] and drift["moved"]
    run = released.run_pipeline("clean")
    assert run["registered"] == 3
    released.approve(3)
    assert released.monitoring()["live_days"] == 0
    released.advance(True)
    after = released.monitoring()
    assert after["cost_per_week"] < after["previous"]["cost_per_week"]
    released.rollback()
    assert released.champion.number == 2 and released.version(3).status == "Rolled back"


def test_pipeline_definition_orders_steps():
    steps = pipeline_definition()["Steps"]
    names = [s["Name"] for s in steps]
    for step in steps:
        assert all(d in names[: names.index(step["Name"])] for d in step["DependsOn"])
