"""Runs a piece of work in a process of its own. A large table can make the solver outgrow a small machine:
then that process is stopped, and the server and its other visitors go on."""
import multiprocessing
import os
import time
from collections.abc import Callable
from pathlib import Path

MEMORY_MB = 90  # what the process may take on top of what it shares with the server
GRACE_SECONDS = 1.0


def _own_mb(pid: int | None) -> float:
    try:
        line = next(x for x in Path(f"/proc/{pid}/status").read_text().splitlines() if x.startswith("RssAnon"))
        return int(line.split()[1]) / 1024
    except (OSError, StopIteration):
        return 0.0  # No /proc on this system, or the process has just ended.


def _child(work: Callable, pipe) -> None:
    try:
        # If memory still runs out between two looks, the system ends this process and not the server.
        Path("/proc/self/oom_score_adj").write_text("1000")
    except OSError:
        pass
    pipe.send(work())
    pipe.close()


def run(work: Callable, seconds: float):
    """The result of `work`, or None if it crashed, took too long or took too much memory."""
    context = multiprocessing.get_context("fork")
    ours, theirs = context.Pipe(duplex=False)
    limit = _own_mb(os.getpid()) + MEMORY_MB
    process = context.Process(target=_child, args=(work, theirs), daemon=True)
    process.start()
    theirs.close()
    stop = time.monotonic() + seconds + GRACE_SECONDS
    try:
        while not ours.poll(0.02):
            if time.monotonic() > stop or _own_mb(process.pid) > limit:
                return None
        return ours.recv()
    except EOFError:
        return None
    finally:
        process.kill()
        process.join()
        ours.close()
