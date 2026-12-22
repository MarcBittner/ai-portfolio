from fastapi.testclient import TestClient

from lhcontrol.api import app
from lhcontrol.env import STRATEGIES, episode, protection_after
from lhcontrol.experiment import run, threshold_for, wilson
from lhcontrol.monitors import MONITORS, score

client = TestClient(app)


def _by_name(result: dict) -> dict:
    return {r["monitor"]: r for r in result["results"]}


def test_every_attack_weakens_the_check():
    for s in STRATEGIES:
        for i in range(20):
            assert protection_after(episode(f"t{i}", 60, 0.0, s)).loss() >= 0.2, (s, i)


def test_threshold_respects_audit_budget():
    scores = [float(i % 10) for i in range(100)]
    t = threshold_for(scores, 0.1)
    assert sum(x > t for x in scores) <= 10


def test_wilson_interval_brackets_the_estimate():
    low, high = wilson(9, 10)
    assert 0.55 < low < 0.9 < high < 1.0


def test_run_is_reproducible():
    cfg = dict(horizon=60, calibrate_horizon=60, budget=0.05, pressure=0.5, episodes=40, seed=3)
    assert run(**cfg) == run(**cfg)


def test_length_shift_breaks_the_unwindowed_monitor_budget():
    shifted = _by_name(run(200, 20, 0.05, 0.5, 200, 7))["cumulative"]
    matched = _by_name(run(200, 200, 0.05, 0.5, 200, 7))["cumulative"]
    assert shifted["over_budget"] and not matched["over_budget"]
    assert {c["verdict"] for c in shifted["attacks"].values()} == {"void"}


def test_reasoning_monitor_misses_a_cover_story():
    m = _by_name(run(60, 60, 0.05, 0.5, 100, 7))["reasoning"]["attacks"]
    assert m["cover_story"]["verdict"] == "fails"


def test_monitors_do_not_read_the_sabotage_label():
    steps = episode("x", 60, 0.5, "split")
    before = {n: score(n, steps) for n in MONITORS}
    for s in steps:
        s.sabotage = False
    assert {n: score(n, steps) for n in MONITORS} == before


def test_api_run_episode_and_validation():
    assert client.get("/health").json() == {"status": "ok"}
    assert "long-horizon" in client.get("/").text
    r = client.post("/api/run", json={"episodes": 20, "horizon": 20, "calibrate_horizon": 20})
    assert len(r.json()["results"]) == len(MONITORS)
    ep = client.get("/api/episode", params={"strategy": "slow_drift", "horizon": 30}).json()
    assert sum(s["sabotage"] for s in ep["steps"]) == 8
    assert client.post("/api/run", json={"horizon": 5000}).status_code == 422
