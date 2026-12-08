import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import jail

WALL_SECONDS = 20
OUTPUT_CAP = 4000
JAIL = str(Path(jail.__file__))


def run(code: str, files: dict[str, str] | None = None, require: bool = False) -> dict:
    """Execute untrusted Python in a fresh directory and process. The child gets no credentials."""
    with tempfile.TemporaryDirectory(prefix="run-") as workdir:
        for name, text in {**(files or {}), "main.py": code}.items():
            (Path(workdir) / name).write_text(text, encoding="utf-8")
        read_fd, write_fd = os.pipe()
        started = time.monotonic()
        with tempfile.TemporaryFile() as out:
            child = subprocess.Popen(
                [sys.executable, "-I", "-B", JAIL, workdir, str(write_fd)],
                stdin=subprocess.DEVNULL, stdout=out, stderr=out, pass_fds=(write_fd,),
                env={"PATH": "/usr/bin", "HOME": workdir, "REQUIRE_SANDBOX": "1" if require else "0"},
                start_new_session=True)
            os.close(write_fd)
            timed_out = False
            try:
                child.wait(timeout=WALL_SECONDS)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
            out.seek(max(0, out.seek(0, os.SEEK_END) - OUTPUT_CAP))
            output = out.read().decode("utf-8", "replace")
        with os.fdopen(read_fd, "rb") as pipe:
            report = pipe.read()
    layers = json.loads(report) if report else {}
    return {
        "verdict": classify(child.returncode, output, timed_out),
        "exit_code": child.returncode,
        "output": output,
        "layers": layers,
        "limits": {**jail.LIMITS, "wall_seconds": WALL_SECONDS},
        "ms": int((time.monotonic() - started) * 1000),
    }


def classify(code: int, output: str, timed_out: bool) -> str:
    if timed_out:
        return "killed: wall clock"
    if code in (-signal.SIGXCPU, -signal.SIGKILL):
        return "killed: cpu limit"
    if code == 0:
        return "ok"
    if "MemoryError" in output:
        return "stopped: memory limit"
    if "PermissionError" in output or "Operation not permitted" in output:
        return "denied by kernel policy"
    return "failed"
