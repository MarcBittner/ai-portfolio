"""Starts worker processes for one job, watches them, and turns what they stored into an answer."""

import hashlib
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import taskqueue
from .builds import BUILDS, CHUNK, CHUNKS, Build, Worker, draw_by_chunk, point_estimate, reference
from .data import Test
from .worker import save_test

LEASE_SECONDS = 3.0
NULL_LEASE_SECONDS = 30.0
NULL_TESTS = 100
# With a true rate of 5 in 100, more than 11 happens about 4 times in 1,000. The method itself runs nearer 7 on the
# sample and higher in small groups, so a build over the limit is held against production on the same tests.
MAX_FALSE = 11
MARGIN = 5
TOLERANCE = 1e-6
KILL_AT = 17
MAX_WORKERS = 3
JOB_SECONDS = 150


class JobFailed(RuntimeError):
    """The message is shown to the reader as it is."""


@dataclass
class Run:
    point: np.ndarray
    low: np.ndarray
    high: np.ndarray
    draws: int
    different: int
    chunks: list[dict]
    seconds: float
    digest: str = field(init=False)

    def __post_init__(self):
        body = self.point.tobytes() + self.low.tobytes() + self.high.tobytes()
        self.digest = hashlib.sha256(body).hexdigest()[:12]


def _work(test: Test, build: Build, tasks: list[tuple[str, int]], workers: int, kill: bool, lease: float,
          watch: Callable[[list[dict]], None]) -> tuple[list[np.ndarray], list[dict]]:
    # One thread per worker: several maths threads would fight for the same core and change the last digits.
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
           "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
    with tempfile.TemporaryDirectory(prefix="gate-") as name:
        folder = Path(name)
        save_test(folder, test)
        taskqueue.create(folder / "queue.db", tasks)
        started = 0

        def start() -> subprocess.Popen:
            nonlocal started
            started += 1
            command = [sys.executable, "-m", "enginegate.worker", name, build.id, str(started),
                       str(KILL_AT if kill else -1), str(lease), str(workers)]
            return subprocess.Popen(command, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

        running = [start() for _ in range(workers)]
        deadline = time.monotonic() + JOB_SECONDS
        try:
            with closing(taskqueue.connect(folder / "queue.db")) as db:
                while True:
                    watch(taskqueue.progress(db))
                    if not taskqueue.waiting(db):
                        break
                    if time.monotonic() > deadline:
                        raise JobFailed(f"Stopped after {JOB_SECONDS} seconds.")
                    for index, process in enumerate(running):
                        if process.poll():
                            if started >= workers + 2:
                                raise JobFailed("The workers stopped three times. The file may be too large for this machine.")
                            running[index] = start()
                    time.sleep(0.05)
                state = taskqueue.progress(db)
                watch(state)
                return taskqueue.collect(db, build.append and tasks[0][0] == "draws"), state
        finally:
            for process in running:
                process.kill()
                process.wait()
                process.stderr.close()


def summarise(test: Test, build: Build, bodies: list[np.ndarray], chunks: list[dict], seconds: float) -> Run:
    draws = np.vstack([body.reshape(-1, test.cells) for body in bodies])
    if draws.std(axis=0).min() < 1e-9:
        raise JobFailed("One lift is the same in every draw, so there is no error to measure. Check the 'after' scores.")
    point = point_estimate(test, build)
    low, high = build.interval(point, draws)
    if not (np.isfinite(low).all() and np.isfinite(high).all()):
        raise JobFailed("The regression has no single answer for this file. Check that scores vary in each group.")
    different = len({body.tobytes() for body in bodies})
    return Run(point, low, high, len(draws), different, chunks, seconds)


def run(test: Test, build: Build, workers: int = 1, kill: bool = False, watch=lambda chunks: None) -> Run:
    began = time.perf_counter()
    tasks = [("draws", chunk) for chunk in range(CHUNKS)]
    bodies, chunks = _work(test, build, tasks, workers, kill, LEASE_SECONDS, watch)
    return summarise(test, build, bodies, chunks, time.perf_counter() - began)


def run_here(test: Test, build: Build) -> Run:
    """The same job without a queue, for the opening page and as a yardstick in the tests."""
    began, own = time.perf_counter(), Worker()
    bodies = [build.solve(test, build.draw(own, chunk, len(test.video))) for chunk in range(CHUNKS)]
    return summarise(test, build, bodies, [], time.perf_counter() - began)


def call(low: float, high: float) -> str:
    return "raises" if low > 0 else "lowers" if high < 0 else "unclear"


def plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def cells(test: Test, result: Run) -> list[dict]:
    names = [(group, video) for group in test.groups for video in test.videos]
    return [
        {"group": group, "video": video, "lift": float(p), "low": float(lo), "high": float(hi), "call": call(lo, hi)}
        for (group, video), p, lo, hi in zip(names, result.point, result.low, result.high, strict=True)
    ]


def flips(test: Test, usual: Run, other: Run) -> list[dict]:
    return [
        {"group": a["group"], "video": a["video"], "from": a["call"], "to": b["call"]}
        for a, b in zip(cells(test, usual), cells(test, other), strict=True)
        if a["call"] != b["call"]
    ]


def cost(work: Callable[[], object]) -> float:
    """Processor time, best of three. Clock time would count the pauses of a machine that is shared or limited."""
    times = []
    for _ in range(3):
        began = time.thread_time()
        work()
        times.append(time.thread_time() - began)
    return min(times)


def false_winners(test: Test, build: Build, watch) -> int:
    tasks = [("null", number) for number in range(NULL_TESTS)]
    bodies, _ = _work(test, build, tasks, MAX_WORKERS, False, NULL_LEASE_SECONDS, watch)
    return int(sum(body[0] for body in bodies))


def moved(usual: Run, other: Run) -> float:
    """The furthest that any end of an interval moves."""
    return float(max(np.abs(other.low - usual.low).max(), np.abs(other.high - usual.high).max()))


def compare_with_reference(test: Test, build: Build) -> dict:
    draws = draw_by_chunk(Worker(), 0, len(test.video))
    build.solve(test, draws[:2])  # the first call pays for loading the maths library
    largest = float(np.abs(build.solve(test, draws) - reference(test, draws)).max())
    return {"largest": largest, "seconds": cost(lambda: build.solve(test, draws)),
            "reference_seconds": cost(lambda: reference(test, draws)),
            "production_seconds": cost(lambda: BUILDS["production"].solve(test, draws))}


def check(test: Test, build: Build, usual: Run, tell: Callable[[str, str, str], None], watch) -> dict:
    """The four questions a build must answer before release. `tell` reports each as it is known."""
    passed: dict[str, bool] = {}

    def report(key: str, ok: bool, text: str) -> None:
        passed[key] = ok
        tell(key, "pass" if ok else "fail", text)

    tell("reference", "running", "")
    parity = compare_with_reference(test, build)
    close = parity["largest"] <= TOLERANCE
    size = "under 0.000001 points" if close else f"{parity['largest']:.2g} points, the limit is 0.000001"
    report("reference", close, f"{CHUNK} draws, {plural(test.cells, 'lift')} each. Largest difference: {size}.")

    tell("workers", "running", "")
    alone = run(test, build, 1, False, watch)
    crowd = run(test, build, MAX_WORKERS, False, watch)
    same = alone.digest == crowd.digest
    detail = f"1 worker gives {alone.digest}, {MAX_WORKERS} workers give {crowd.digest}."
    if crowd.different < CHUNKS:
        detail += f" Only {crowd.different} of {CHUNKS} chunks hold different draws: workers repeated each other."
    report("workers", same, detail)

    tell("killed", "running", "")
    hurt = run(test, build, MAX_WORKERS, True, watch)
    again = [c["number"] for c in hurt.chunks if c["tries"] > 1]
    detail = f"Chunk {', '.join(map(str, again))} ran again. {hurt.draws:,} draws counted, {CHUNK * CHUNKS:,} expected. "
    detail += f"Result {hurt.digest}, undisturbed {alone.digest}."
    report("killed", hurt.digest == alone.digest and hurt.draws == CHUNK * CHUNKS, detail)

    tell("false", "running", "")
    wrong = false_winners(test, build, watch)
    detail = f"{wrong} of {NULL_TESTS} tests without an effect got a call. The aim is 5"
    if wrong <= MAX_FALSE:
        report("false", True, f"{detail}, up to {MAX_FALSE} pass.")
    else:
        usually = false_winners(test, BUILDS["production"], watch)
        fair = wrong <= usually + MARGIN
        detail += f". Production gets {usually} on the same tests"
        report("false", fair, detail + (", so the method calls too often on this file, not only this build." if fair else "."))

    shown = max((alone, crowd, hurt), key=lambda other: (len(flips(test, usual, other)), moved(usual, other)))
    return {"passed": passed, "speed": parity, "flips": flips(test, usual, shown),
            "shift": float(np.abs(shown.point - usual.point).max()), "moved": moved(usual, shown), "run": shown}


def uncorrected(test: Test) -> int:
    """How many cells a plain 95% interval would call."""
    result = run_here(test, BUILDS["plain"])
    return int(((result.low > 0) | (result.high < 0)).sum())

