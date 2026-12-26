"""One job at a time, so visitors share a small machine without slowing each other's workers."""

import logging
import secrets
import threading
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from .data import BadFile
from .runner import JobFailed

log = logging.getLogger(__name__)
KEPT = 60
MAX_WAITING = 6


@dataclass
class Job:
    work: Callable[["Job"], dict] | None
    id: str = field(default_factory=lambda: secrets.token_urlsafe(12))
    status: str = "waiting"
    steps: dict[str, dict] = field(default_factory=dict)
    chunks: list[dict] = field(default_factory=list)
    result: dict | None = None
    error: str | None = None

    def tell(self, key: str, state: str, text: str) -> None:
        self.steps[key] = {"state": state, "text": text}

    def watch(self, chunks: list[dict]) -> None:
        self.chunks = chunks


class Full(Exception):
    pass


class Desk:
    def __init__(self):
        self.jobs: OrderedDict[str, Job] = OrderedDict()
        self.queue: deque[Job] = deque()
        self.wake = threading.Condition()
        threading.Thread(target=self._serve, daemon=True).start()

    def add(self, work: Callable[[Job], dict]) -> Job:
        with self.wake:
            if len(self.queue) >= MAX_WAITING:
                raise Full
            job = Job(work)
            self.jobs[job.id] = job
            while len(self.jobs) > KEPT:
                self.jobs.popitem(last=False)
            self.queue.append(job)
            self.wake.notify()
            return job

    def view(self, job_id: str) -> dict | None:
        with self.wake:
            job = self.jobs.get(job_id)
            if job is None:
                return None
            ahead = self.queue.index(job) + 1 if job in self.queue else 0
        return {"id": job.id, "status": job.status, "ahead": ahead, "steps": dict(job.steps), "chunks": job.chunks,
                "result": job.result, "error": job.error}

    def _serve(self) -> None:
        while True:
            with self.wake:
                while not self.queue:
                    self.wake.wait()
                job = self.queue.popleft()
                job.status = "running"
            try:
                job.result = job.work(job)
                job.status = "done"
            except (BadFile, JobFailed) as problem:
                job.error, job.status = str(problem), "failed"
            except np.linalg.LinAlgError:
                job.error, job.status = "The regression has no single answer for this file.", "failed"
            except Exception:
                log.exception("job failed")
                job.error, job.status = "The job failed on our side. Run it again.", "failed"
            finally:
                job.work = None  # it holds the visitor's rows
