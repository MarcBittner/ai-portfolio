import numpy as np
import pytest

from podcap import agent, plant
from podcap.model import fit


@pytest.fixture(scope="module")
def model():
    return fit(plant.telemetry())


def test_fit_tracks_the_facility(model):
    estimate, _ = model.inlets(plant.today())
    assert np.abs(estimate - plant.true_inlets(plant.today())).max() < 1.5


def test_racks_without_sensors_are_less_certain(model):
    _, sd = model.inlets(plant.today())
    seen = [sd[i] for i, r in enumerate(plant.RACKS) if r in plant.SENSORED]
    unseen = [sd[i] for i, r in enumerate(plant.RACKS) if r not in plant.SENSORED]
    assert min(unseen) > max(seen)


def test_less_telemetry_widens_the_error_bar(model):
    short = fit(plant.telemetry(days=1, dropout=0.9))
    assert short.inlets(plant.today())[1].mean() > model.inlets(plant.today())[1].mean()


@pytest.mark.parametrize("rows,need_n1", [("AB", True), ("B", True), ("AB", False)])
def test_every_step_of_every_plan_keeps_the_limits(model, rows, need_n1):
    usable = int(agent.usable_kw(model, plant.today(), rows, need_n1))
    for kw in range(1, usable + 1):
        answer = agent.ask(model, kw, rows, need_n1)
        assert answer["feasible"] and all(step["ok"] for step in answer["plan"]), kw


def test_refusal_names_the_binding_limit(model):
    answer = agent.ask(model, 30, "B", True)
    assert not answer["feasible"]
    assert "busway" in answer["blockers"][0]
    assert agent.execute(model, 30, "B", True, "none")["status"] == "refused"


def test_healthy_run_completes(model):
    run = agent.execute(model, 24, "AB", True, "none")
    assert run["status"] == "completed"
    assert run["final"]["it_kw"] == pytest.approx(sum(plant.BASE_LOAD) + 24)


@pytest.mark.parametrize("fault", ["crah", "blanking"])
def test_faults_are_caught_and_rolled_back(model, fault):
    run = agent.execute(model, 24, "AB", True, fault)
    assert run["status"] == "rolled_back"
    assert run["final"]["it_kw"] < sum(plant.BASE_LOAD) + 24
