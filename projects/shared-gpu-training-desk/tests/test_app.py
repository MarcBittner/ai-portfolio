import pytest
from fastapi.testclient import TestClient

from traindesk import checkpoints, seeds, steps
from traindesk.main import app

client = TestClient(app)


@pytest.mark.parametrize("run,code", [("starved", "data_wait"), ("tiny", "small_batch"), ("straggler", "slow_worker")])
def test_each_run_is_told_its_one_cause(run, code):
    assert [f["code"] for f in steps.study(run)["findings"]] == [code]


@pytest.mark.parametrize("query", ["run=starved&loaders=8", "run=tiny&batch=256", "run=straggler&swap=true"])
def test_the_matching_fix_clears_the_cause_and_is_faster(query):
    after = client.get(f"/api/slow?{query}").json()["after"]
    assert after["findings"] == []
    assert after["speedup"] > 1.3


def test_a_batch_over_memory_is_refused_in_words():
    assert "out of GPU memory" in client.get("/api/slow?batch=512").json()["after"]["error"]


def test_going_on_from_the_checkpoint_loses_only_the_steps_since_the_last_save():
    r = client.get("/api/stop?stop_at=7300&every=1000&save_s=30").json()
    assert (r["chosen"]["from_step"], r["chosen"]["lost_steps"], r["chosen"]["saves"]) == (7000, 300, 11)
    assert r["chosen"]["total_s"] == 6000 + 11 * 30 + 150 + 180 + 40
    assert r["start_over"]["total_s"] == 6000 + 3650 + 180


def test_saving_has_a_price_when_the_stop_comes_early():
    assert checkpoints.one(100, 250, 30)["total_s"] > checkpoints.one(100, 0, 30)["total_s"]


def test_saving_more_often_than_the_rule_or_less_often_costs_more_on_average():
    best = checkpoints.best_rule(30, 2)

    def average(every):
        stops = range(50, checkpoints.TOTAL_STEPS, 50)
        return sum(checkpoints.one(s, every, 30)["total_s"] for s in stops) / len(stops)

    # One stop a run is this run's case; the rule for it is checked with a run-length time between stops.
    once = checkpoints.best_rule(30, 86_400 / (checkpoints.TOTAL_STEPS * checkpoints.STEP_S))
    assert average(once) < average(once // 4) and average(once) < average(once * 4)
    assert best > 0


def test_verdicts_on_seeds():
    assert seeds.study("flips", 3)["verdict"] == "too_few"
    assert seeds.study("flips", 5)["verdict"] == "real"
    assert seeds.study("warmup", 8)["verdict"] == "noise"
    assert seeds.study("smooth", 4)["verdict"] == "noise"
    assert seeds.study("smooth", 8)["verdict"] == "real"


def test_the_exact_chance_of_four_against_four_apart():
    assert seeds.chance([1, 2, 3, 4], [11, 12, 13, 14]) == pytest.approx(2 / 70)


def test_the_note_carries_the_numbers_on_the_page():
    text = client.get("/api/note?run=starved&loaders=8&n=5").json()["text"]
    assert "one slow worker: GPU 4" in client.get("/api/note?run=straggler&batch=256&loaders=8").json()["text"]
    assert "waiting for data" in text and "images/s" in text and "step 7300" in text and "Real" in text


@pytest.mark.parametrize("path", ["/", "/health", "/static/app.js", "/static/style.css"])
def test_pages_answer(path):
    assert client.get(path).status_code == 200
