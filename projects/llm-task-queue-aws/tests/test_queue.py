from llmqueue.queue import Queue
from llmqueue.sim import SimParams, run, tune


def test_in_flight_message_is_invisible_then_redelivered():
    q = Queue(visibility_timeout=10, max_receives=3)
    q.send("a", {}, 0)
    assert q.receive(0).id == "a"
    assert q.receive(5) is None
    assert q.receive(10).receives == 2


def test_dead_letter_after_max_receives():
    q = Queue(visibility_timeout=1, max_receives=2)
    q.send("a", {}, 0)
    q.receive(0)
    q.receive(1)
    assert q.receive(2) is None
    assert q.depth(2)["dead_letter"] == 1


def test_send_with_same_id_is_ignored():
    q = Queue()
    assert q.send("a", {}, 0)
    assert not q.send("a", {}, 1)


def test_delete_removes_message():
    q = Queue(visibility_timeout=1)
    q.send("a", {}, 0)
    q.receive(0)
    q.delete("a")
    assert q.receive(5) is None
    assert q.depth(5)["done"] == 1


def test_every_job_is_accounted_for():
    r = run(SimParams(jobs=300, failure_rate=0.2, poison_rate=0.05))
    assert r["completed"] + r["dead_lettered"] == 300
    assert r["lost"] == 0
    assert r["dead_lettered"] > 0


def test_short_visibility_timeout_causes_duplicate_executions_but_one_effect_each():
    short = run(SimParams(jobs=200, visibility_timeout=1.0, failure_rate=0, poison_rate=0))
    long = run(SimParams(jobs=200, visibility_timeout=60.0, failure_rate=0, poison_rate=0))
    assert short["duplicate_executions"] > 0
    assert long["duplicate_executions"] == 0
    assert short["effects_applied"] == short["completed"] == 200


def test_more_workers_finish_sooner():
    few = run(SimParams(jobs=300, workers=2, failure_rate=0, poison_rate=0))
    many = run(SimParams(jobs=300, workers=16, failure_rate=0, poison_rate=0))
    assert many["makespan_seconds"] < few["makespan_seconds"] / 4


def test_simulation_is_deterministic():
    assert run(SimParams(seed=3)) == run(SimParams(seed=3))


def test_tune_rows_show_duplicates_falling_with_longer_timeout():
    rows = tune(SimParams(jobs=200, failure_rate=0, poison_rate=0))
    assert rows[0]["duplicate_executions"] > rows[-1]["duplicate_executions"] == 0


def test_worker_utilization_never_exceeds_one():
    assert 0 < run(SimParams(jobs=100, poison_rate=0.2))["worker_utilization"] <= 1.0
