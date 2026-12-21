"""Batch jobs: bounded concurrency, per-row retries with backoff, progress, partial-failure recovery."""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field

from . import model

MAX_ATTEMPTS = 3
CONCURRENCY = 4
ROW_SECONDS = 0.06
BACKOFF = 0.05


class TransientError(Exception):
    pass


class PermanentError(Exception):
    pass


@dataclass
class Row:
    sample_id: str
    descriptors: dict
    status: str = "pending"
    attempts: int = 0
    result: dict | None = None
    error: str | None = None


@dataclass
class Job:
    id: str
    tenant: str
    rows: list[Row]
    runs: int = 0
    state: str = "queued"
    retried_rows: int = 0
    task: asyncio.Task | None = field(default=None, repr=False)

    def public(self, with_rows: bool = True) -> dict:
        done = sum(r.status == "ok" for r in self.rows)
        failed = sum(r.status == "failed" for r in self.rows)
        out = {
            "id": self.id,
            "state": self.state,
            "total": len(self.rows),
            "done": done,
            "failed": failed,
            "pending": len(self.rows) - done - failed,
            "runs": self.runs,
            "retries_used": sum(max(0, r.attempts - 1) for r in self.rows),
        }
        if with_rows:
            out["rows"] = [
                {"sample_id": r.sample_id, "status": r.status, "attempts": r.attempts, "result": r.result, "error": r.error} for r in self.rows
            ]
        return out


def infer(row: Row, run: int) -> dict:
    """Simulated serving faults keyed by sample id suffix: -flaky fails twice, -outage fails until the second run, -poison never works."""
    sid = row.sample_id
    if sid.endswith("-poison"):
        raise PermanentError("model rejected this input: descriptor combination outside the training domain")
    if sid.endswith("-flaky") and row.attempts <= 2:
        raise TransientError("upstream timeout")
    if sid.endswith("-outage") and run == 1:
        raise TransientError("model backend unavailable")
    return model.predict("2", row.descriptors)


async def _do_row(job: Job, row: Row, sem: asyncio.Semaphore, run: int) -> None:
    async with sem:
        row.error = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            row.attempts += 1
            await asyncio.sleep(ROW_SECONDS)
            try:
                row.result = infer(row, run)
                row.status, row.error = "ok", None
                return
            except PermanentError as e:
                row.status, row.error = "failed", f"permanent: {e}"
                return
            except TransientError as e:
                row.status, row.error = "failed", f"gave up after {attempt} attempts: {e}"
                if attempt < MAX_ATTEMPTS:
                    await asyncio.sleep(BACKOFF * 2 ** (attempt - 1))


async def _run(job: Job, only_failed: bool) -> None:
    job.runs += 1
    job.state = "running"
    sem = asyncio.Semaphore(CONCURRENCY)
    todo = [r for r in job.rows if (r.status == "failed" if only_failed else True)]
    for r in todo:
        r.status = "pending"
        r.attempts = 0
    await asyncio.gather(*(_do_row(job, r, sem, job.runs) for r in todo))
    job.state = "done" if all(r.status == "ok" for r in job.rows) else "partial"


class JobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._idem: dict[tuple[str, str], str] = {}

    def submit(self, tenant: str, rows: list[tuple[str, dict]], idem: str | None) -> tuple[Job, bool]:
        if idem and (tenant, idem) in self._idem:
            return self._jobs[self._idem[(tenant, idem)]], False
        job = Job(uuid.uuid4().hex[:12], tenant, [Row(s, d) for s, d in rows])
        self._jobs[job.id] = job
        if idem:
            self._idem[(tenant, idem)] = job.id
        job.task = asyncio.get_running_loop().create_task(_run(job, False))
        return job, True

    def get(self, tenant: str, job_id: str) -> Job | None:
        j = self._jobs.get(job_id)
        return j if j and j.tenant == tenant else None

    def list(self, tenant: str) -> list[Job]:
        return [j for j in self._jobs.values() if j.tenant == tenant]

    def retry_failed(self, job: Job) -> int:
        n = sum(r.status == "failed" for r in job.rows)
        if n and job.state != "running":
            job.retried_rows += n
            job.task = asyncio.get_running_loop().create_task(_run(job, True))
        return n
