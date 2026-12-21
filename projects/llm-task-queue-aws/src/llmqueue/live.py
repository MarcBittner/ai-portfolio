from __future__ import annotations

import asyncio
import hashlib
import time
from dataclasses import dataclass, field

from .queue import Queue

MODEL_LABEL = "simulated model (no external LLM call)"


def fake_completion(prompt: str) -> dict:
    words = prompt.split()
    digest = hashlib.sha256(prompt.encode()).hexdigest()[:8]
    return {"text": f"[{digest}] summary of {len(words)} words: " + " ".join(words[:6]), "tokens_in": len(words), "tokens_out": 12, "model": MODEL_LABEL}


@dataclass
class Bucket:
    capacity: int = 5
    refill_per_second: float = 1.0
    tokens: float = 5.0
    stamp: float = 0.0

    def take(self, now: float) -> float:
        self.tokens = min(self.capacity, self.tokens + (now - self.stamp) * self.refill_per_second)
        self.stamp = now
        if self.tokens >= 1:
            self.tokens -= 1
            return 0.0
        return (1 - self.tokens) / self.refill_per_second


@dataclass
class Service:
    queue: Queue = field(default_factory=lambda: Queue(visibility_timeout=10.0, max_receives=3))
    jobs: dict[str, dict] = field(default_factory=dict)
    idem: dict[str, str] = field(default_factory=dict)
    buckets: dict[str, Bucket] = field(default_factory=dict)
    counter: int = 0
    delay: float = 0.05

    def submit(self, tenant: str, prompt: str, idem_key: str | None, now: float) -> tuple[dict, bool, float]:
        scope = f"{tenant}:{idem_key}" if idem_key else None
        if scope and scope in self.idem:
            return self.jobs[self.idem[scope]], False, 0.0
        wait = self.buckets.setdefault(tenant, Bucket(stamp=now)).take(now)
        if wait:
            return {}, False, wait
        self.counter += 1
        job_id = f"job-{self.counter:05d}"
        job = {"id": job_id, "tenant": tenant, "prompt": prompt, "status": "queued", "attempts": 0, "result": None}
        self.jobs[job_id] = job
        if scope:
            self.idem[scope] = job_id
        self.queue.send(job_id, {}, now)
        return job, True, 0.0

    async def work_once(self) -> bool:
        m = self.queue.receive(time.monotonic())
        if m is None:
            return False
        job = self.jobs[m.id]
        job["status"], job["attempts"] = "running", m.receives
        await asyncio.sleep(self.delay)
        job["result"] = fake_completion(job["prompt"])
        job["status"] = "done"
        self.queue.delete(m.id)
        return True

    async def run_forever(self) -> None:
        while True:
            if not await self.work_once():
                await asyncio.sleep(0.02)
