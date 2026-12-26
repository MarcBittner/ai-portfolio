import time
from contextlib import closing

import numpy as np
import pytest

from enginegate import data, runner, taskqueue
from enginegate.builds import BUILDS, CHUNKS


def test_a_lease_that_runs_out_is_given_to_another_worker(tmp_path):
    taskqueue.create(tmp_path / "q", [("draws", 0)])
    with closing(taskqueue.connect(tmp_path / "q")) as db:
        assert taskqueue.lease(db, 1, 60) == (1, "draws", 0)
        assert taskqueue.lease(db, 2, 60) is None
        db.execute("UPDATE task SET lease = 0")
        assert taskqueue.lease(db, 2, 60) == (1, "draws", 0)
        body = np.ones(3).tobytes()
        taskqueue.finish(db, 1, 2, body)
        taskqueue.finish(db, 1, 1, body)  # the first worker was only slow
        assert len(taskqueue.collect(db, False)) == 1
        assert not taskqueue.waiting(db)


def test_one_three_and_a_killed_worker_give_the_same_bytes(sample):
    build = BUILDS["batch"]
    usual = runner.run_here(sample, build)
    assert runner.run(sample, build, 3).digest == usual.digest
    hurt = runner.run(sample, build, 3, kill=True)
    assert hurt.digest == usual.digest
    lost = [c for c in hurt.chunks if c["tries"] > 1]
    assert [c["number"] for c in lost] == [runner.KILL_AT]


def test_a_single_killed_worker_is_replaced(sample):
    hurt = runner.run(sample, BUILDS["batch"], 1, kill=True)
    assert {c["worker"] for c in hurt.chunks} == {1, 2}
    assert hurt.draws == 2000


@pytest.mark.parametrize(
    ("name", "failed"),
    [("batch", []), ("stream", ["workers", "killed"]), ("append", ["killed"]), ("small", ["reference"]), ("plain", ["false"])],
)
def test_each_faulty_build_is_caught_by_its_own_check(sample, name, failed):
    told = {}
    found = runner.check(sample, BUILDS[name], runner.run_here(sample, BUILDS["production"]),
                         lambda key, state, text: told.update({key: text}), lambda chunks: None)
    assert [key for key, ok in found["passed"].items() if not ok] == failed
    if name == "append":
        assert "2,050 draws counted, 2,000 expected" in told["killed"]
    if name == "stream":
        assert f"of {CHUNKS} chunks hold different draws" in told["workers"]
    if name == "plain":
        assert {f["from"] for f in found["flips"]} == {"unclear"}
    assert found["moved"] < 1e-6 if name == "batch" else found["moved"] > 0


def small_test() -> data.Test:
    rng = np.random.default_rng(7)
    rows = [f"{video},{rng.uniform(0.5, 2):.2f},{rng.integers(0, 101)},{rng.integers(0, 101)}"
            for _ in range(16) for video in ("control", "film")]
    return data.read("\n".join(["content,weight,before,after", *rows]))


@pytest.mark.parametrize("_", range(3))
def test_each_worker_takes_part_even_when_the_job_is_short(_):
    # Otherwise the first worker does the whole job, and a build that repeats draws passes the check.
    crowd = runner.run(small_test(), BUILDS["stream"], 3)
    assert {c["worker"] for c in crowd.chunks} == {1, 2, 3}
    assert crowd.different < CHUNKS


def test_a_sound_build_is_not_blamed_for_small_groups():
    # 16 people a video: the method itself calls too often here, in production as much as in the new build.
    small = small_test()
    told = {}
    found = runner.check(small, BUILDS["batch"], runner.run_here(small, BUILDS["production"]),
                         lambda key, state, text: told.update({key: text}), lambda chunks: None)
    assert found["passed"]["false"]
    assert "Production gets" in told["false"]


def test_time_is_processor_time():
    assert runner.cost(lambda: time.sleep(0.05)) < 0.02
