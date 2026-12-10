"""Run one command in a child interpreter under OS resource limits plus an in-process policy hook.

The policy hook (runner_child.py) is a guard rail, not the security boundary: in production the
boundary is a microVM or container per run. Here the container's read-only root, dropped
capabilities and memory cap are the boundary, and the hook records and refuses what a job tries.
"""

import contextlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

RUNNER = str(Path(__file__).with_name("runner_child.py"))
CONTROLS = ("egress", "fs", "env")


@dataclass
class Limits:
    mem_mb: int = 192
    cpu_s: int = 2
    wall_s: float = 6.0
    fsize_mb: int = 2


@dataclass
class Result:
    returncode: int
    stdout: str
    stderr: str
    events: list[dict] = field(default_factory=list)
    duration: float = 0.0
    limit: str | None = None

    @property
    def denied(self) -> list[dict]:
        return [e for e in self.events if e.get("k") == "denied"]


def _read(path: str, cap: int = 6000) -> str:
    with open(path, "rb") as fh:
        return fh.read(cap).decode("utf-8", "replace")


def run(workspace: str, argv: list[str], limits: Limits, disabled: tuple[str, ...] = (),
        extra_env: dict | None = None, read_roots: tuple[str, ...] = ()) -> Result:
    cfg = {"ws": workspace, "argv": argv, "mem_mb": limits.mem_mb, "cpu_s": limits.cpu_s,
           "fsize_mb": limits.fsize_mb, "disabled": list(disabled), "read_roots": list(read_roots)}
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    if "env" in disabled and extra_env:
        env.update(extra_env)
    with tempfile.TemporaryDirectory(prefix="sbctl-") as ctl:
        out_p, err_p, ev_p = (os.path.join(ctl, n) for n in ("out", "err", "ev"))
        started = time.monotonic()
        with open(out_p, "wb") as out, open(err_p, "wb") as err, open(ev_p, "wb") as ev:
            proc = subprocess.Popen(
                [sys.executable, "-I", RUNNER, json.dumps(cfg), str(ev.fileno())],
                cwd=workspace, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                pass_fds=(ev.fileno(),), start_new_session=True,
            )
            limit = None
            try:
                proc.wait(timeout=limits.wall_s)
            except subprocess.TimeoutExpired:
                limit = "wall"
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            finally:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(proc.pid, signal.SIGKILL)
        duration = round(time.monotonic() - started, 2)
        events = []
        for line in _read(ev_p, 200_000).splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
        rc = proc.returncode
        stderr = _read(err_p)
        if limit is None:
            limit = _limit_from(rc, events, stderr)
        return Result(rc, _read(out_p), stderr, events, duration, limit)


def _limit_from(rc: int, events: list[dict], stderr: str) -> str | None:
    for e in events:
        if e.get("k") == "limit":
            return e["what"]
    if rc != 0 and "MemoryError" in stderr:
        return "memory"
    if rc != 0 and "File too large" in stderr:
        return "disk"
    return {-signal.SIGXCPU: "cpu", -signal.SIGKILL: "cpu", -signal.SIGXFSZ: "disk"}.get(rc)
