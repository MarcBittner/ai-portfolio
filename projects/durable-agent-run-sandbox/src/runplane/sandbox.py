import os
import select
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import jail

WALL_SECONDS = 20
OUTPUT_CAP = 4000
MAX_OUTPUT = 1 << 20
JAIL = str(Path(jail.__file__))
NOT_RUN = "not run: no kernel sandbox"
WALL_CLOCK = "killed: wall clock"
TOO_MUCH = "stopped: too much output"


def run(code: str, files: dict[str, str] | None = None) -> dict:
    """Execute untrusted Python in a fresh directory and process. The child gets no credentials.

    Without the kernel lock not one line of the code runs, and the verdict is NOT_RUN.
    """
    with tempfile.TemporaryDirectory(prefix="run-") as workdir:
        for name, text in {**(files or {}), "main.py": code}.items():
            (Path(workdir) / name).write_text(text, encoding="utf-8", errors="replace")
        read_fd, write_fd = os.pipe()
        started = time.monotonic()
        try:
            try:
                child = subprocess.Popen(
                    [sys.executable, "-I", "-B", JAIL, workdir, str(write_fd), str(os.getpid())],
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0,
                    pass_fds=(write_fd,), env={"PATH": "/usr/bin", "HOME": workdir}, start_new_session=True)
            finally:
                os.close(write_fd)
            printed, stopped = _watch(child, started + WALL_SECONDS)
            # written by the jail before the first line of the code, which finds this pipe closed
            report = os.read(read_fd, 1000)
        finally:
            os.close(read_fd)
    output = printed[-OUTPUT_CAP:].decode("utf-8", "replace")
    locked = report == jail.LOCKED
    if locked:
        verdict = stopped or classify(child.returncode, output)
    else:
        verdict = NOT_RUN
        why = report.decode("utf-8", "replace") or output.strip()[-300:] or "no answer from it"
        output = f"refusing to run untrusted code: kernel sandbox unavailable on this host ({why})"
    return {
        "verdict": verdict,
        "exit_code": child.returncode,
        "output": output,
        "layers": dict.fromkeys(("landlock", "seccomp"), "enforced" if locked else "unavailable"),
        "limits": {**jail.LIMITS, "wall_seconds": WALL_SECONDS},
        "ms": int((time.monotonic() - started) * 1000),
    }


def _watch(child: subprocess.Popen, deadline: float) -> tuple[bytes, str]:
    """Read what the child prints until it ends, runs out of time or prints too much."""
    printed, stopped = bytearray(), ""
    poll = select.poll()
    poll.register(child.stdout, select.POLLIN)
    try:
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                stopped = WALL_CLOCK
                break
            if not poll.poll(left * 1000):
                continue
            chunk = os.read(child.stdout.fileno(), 65536)
            if not chunk:
                break
            printed += chunk
            if len(printed) > MAX_OUTPUT:
                stopped = TOO_MUCH
                break
        if not stopped:
            try:
                child.wait(max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                stopped = WALL_CLOCK
    finally:
        if child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL)
        child.wait()
        child.stdout.close()
    return bytes(printed), stopped


def classify(code: int, output: str) -> str:
    if code in (-signal.SIGXCPU, -signal.SIGKILL):
        return "killed: cpu limit"
    if code == 0:
        return "ok"
    if "MemoryError" in output:
        return "stopped: memory limit"
    refusals = ("PermissionError", "Operation not permitted", "can't start new thread")
    if any(text in output for text in refusals):
        return "denied by kernel policy"
    return "failed"
