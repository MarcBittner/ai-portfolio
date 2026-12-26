"""One worker process: python -m enginegate.worker FOLDER BUILD NUMBER KILL_AT LEASE_SECONDS WORKERS"""

import os
import signal
import sys
import time
from contextlib import closing
from pathlib import Path

import numpy as np

from . import taskqueue
from .builds import BUILDS, CHUNK, Worker, point_estimate
from .data import Test

NULL_CHUNKS = 4
START_SECONDS = 15.0
HOLD_SECONDS = 2.0  # below the lease, so a chunk in hand is not given away


def save_test(folder: Path, test: Test) -> None:
    np.savez(folder / "test.npz", video=test.video, weight=test.weight, before=test.before, after=test.after,
             members=test.members, shape=[len(test.videos), len(test.groups)])


def load_test(folder: Path) -> Test:
    with np.load(folder / "test.npz") as f:
        videos, groups = f["shape"]
        return Test([""] * videos, [""] * groups, f["video"], f["weight"], f["before"], f["after"], f["members"], [])


def null_test(test: Test, build, number: int) -> bool:
    """Shuffles who saw which video, so no video has an effect. True when the build still calls one."""
    rng = np.random.default_rng([99, number])
    shuffled = Test(test.videos, test.groups, rng.permutation(test.video), test.weight, test.before, test.after,
                    test.members, [])
    own = Worker(1_000 + number)
    draws = np.vstack([build.solve(shuffled, build.draw(own, c, len(test.video))) for c in range(NULL_CHUNKS)])
    low, high = build.interval(point_estimate(shuffled, build), draws)
    return bool(((low > 0) | (high < 0)).any())


def meet(folder: Path, place: str, number: int, workers: int, seconds: float) -> None:
    """Waits for the others, so that a short job is not over before the last worker has started.

    A replacement for a dead worker does not wait, and nobody waits longer than `seconds` for one that died early.
    """
    if number > workers:
        return
    (folder / f"{place}-{number}").touch()
    late = time.monotonic() + seconds
    while len(list(folder.glob(f"{place}-*"))) < workers and time.monotonic() < late:
        time.sleep(0.005)


def main(folder: Path, build_id: str, number: int, kill_at: int, seconds: float, workers: int) -> None:
    test, build, own = load_test(folder), BUILDS[build_id], Worker()
    meet(folder, "ready", number, workers, START_SECONDS)
    first = True
    with closing(taskqueue.connect(folder / "queue.db")) as db:
        while True:
            job = taskqueue.lease(db, number, seconds)
            if job is None:
                if not taskqueue.waiting(db):
                    return
                time.sleep(0.05)
                continue
            task, kind, item = job
            if first:
                meet(folder, "leased", number, workers, HOLD_SECONDS)
                first = False
            if kind == "null":
                taskqueue.finish(db, task, number, np.array([float(null_test(test, build, item))]).tobytes())
                continue
            body = build.solve(test, build.draw(own, item, len(test.video)))
            assert body.shape == (CHUNK, test.cells)
            if build.append:
                taskqueue.append(db, task, number, body.tobytes())
            if item == kill_at and not (folder / "killed").exists():
                (folder / "killed").touch()
                os.kill(os.getpid(), signal.SIGKILL)
            if build.append:
                taskqueue.acknowledge(db, task)
            else:
                taskqueue.finish(db, task, number, body.tobytes())


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5]), int(sys.argv[6]))
