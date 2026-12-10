"""Start a worker for a run and replace it if it dies before the run finishes."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from .store import Store

FINISHED = ("completed", "held", "failed")
MAX_WORKERS = 3


async def supervise(store: Store, run_id: str, env: dict[str, str] | None = None, timeout: float = 90) -> str:
    source = str(Path(__file__).resolve().parents[1])
    path = os.pathsep.join(p for p in (source, os.environ.get("PYTHONPATH")) if p)
    child_env = {**os.environ, "PYTHONPATH": path, "RUN_DB": store.path, **(env or {})}
    for _ in range(MAX_WORKERS):
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "processrun.worker", run_id, env=child_env,
            stdout=asyncio.subprocess.DEVNULL)
        store.log(run_id, "worker started", worker=proc.pid)
        try:
            code = await asyncio.wait_for(proc.wait(), timeout)
        except TimeoutError:
            proc.kill()
            code = await proc.wait()
        status = store.run(run_id)["status"]
        if status in FINISHED:
            return status
        store.worker_lost(run_id, proc.pid)
        store.log(run_id, "worker lost, starting a replacement", "error", worker=proc.pid, exit_code=code)
    store.set_status(run_id, "failed")
    return "failed"
