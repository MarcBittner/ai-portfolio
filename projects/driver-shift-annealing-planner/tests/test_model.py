import pytest
from fastapi.testclient import TestClient

from shiftplan import exact, quantum
from shiftplan.app import app
from shiftplan.rules import by_hand, score
from shiftplan.scenario import default_scenario

client = TestClient(app)


def test_default_annealing_roster_is_legal_and_no_cheaper_than_the_optimum():
    s = default_scenario()
    best = exact.solve(s)
    sampled = quantum.anneal(s, penalty=2, reads=100, sweeps=1000, seed=11)
    assert best["feasible"] and best["broken"] == 0
    assert sampled["broken"] == 0
    assert sampled["against_preference"] >= best["against_preference"]
    assert score(s, by_hand(s))["against_preference"] > sampled["against_preference"]


def test_energy_of_the_optimum_equals_its_preference_cost():
    """A legal roster must pay no penalty, or the quadratic model and the linear one disagree."""
    s = default_scenario()
    chosen = {(name, slot) for name, slot in exact.solve(s)["roster"]}
    bqm = quantum.build_bqm(s, penalty=4)
    fixed = {quantum.var(i, slot): int((s.drivers[i].name, slot) in chosen) for i, slot in s.available()}
    slack = [v for v in bqm.variables if v not in fixed]
    for v, value in fixed.items():
        bqm.fix_variable(v, value)
    lowest = min(bqm.energy({v: (n >> k) & 1 for k, v in enumerate(slack)}) for n in range(2 ** len(slack)))
    assert lowest == pytest.approx(exact.solve(s)["against_preference"])


def test_day_off_is_never_a_variable():
    s = default_scenario()
    assert s.drivers[0].days_off == ["Mon"]
    assert quantum.var(0, "Mon-AM") not in quantum.build_bqm(s, 2).variables


def test_weak_penalty_breaks_rules():
    assert quantum.anneal(default_scenario(), penalty=0.25, reads=50, sweeps=500, seed=11)["broken"] > 0


def test_impossible_demand_is_reported():
    s = default_scenario()
    s.demand["Sat-AM"] = 12
    assert exact.solve(s)["feasible"] is False


def test_lp_file_lists_every_decision_variable():
    s = default_scenario()
    body = client.post("/api/lp", json={"scenario": s.model_dump()}).text
    assert body.startswith("Minimize") and body.rstrip().endswith("End")
    assert body.split("Binaries")[1].count("x_d") == len(s.available())


def test_solve_endpoint_and_bad_input():
    s = default_scenario().model_dump()
    out = client.post("/api/solve", json={"scenario": s, "reads": 20, "sweeps": 200}).json()
    assert set(out) == {"hand", "annealing", "exact"}
    s["drivers"][0]["min_shifts"] = 6
    s["drivers"][0]["max_shifts"] = 1
    assert client.post("/api/solve", json={"scenario": s}).status_code == 422
