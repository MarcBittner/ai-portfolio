"""One workspace: intake, retries with backoff, dead letters, review leases and the audit chain.

Time is simulated (seconds on a counter) so retries and lease expiry are visible without waiting.
"""

import hashlib
import json
from dataclasses import asdict, dataclass, field

from . import hashing

MAX_ATTEMPTS = 4
BACKOFF_S = 2
LEASE_S = 300


class Refused(Exception):
    pass


class Transient(Exception):
    pass


class Permanent(Exception):
    pass


@dataclass
class Job:
    id: str
    key: str
    partner: str
    source: str
    seed: int
    transform: str
    fault: str
    state: str = "waiting"
    attempts: int = 0
    run_at: int = 0
    errors: list[str] = field(default_factory=list)
    result: dict | None = None
    reviewer: str | None = None
    lease_until: int = 0
    decision: dict | None = None
    note: dict | None = None


class AuditLog:
    def __init__(self):
        self.entries: list[dict] = []

    @staticmethod
    def digest(entry: dict) -> str:
        body = {k: v for k, v in entry.items() if k != "hash"}
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()

    def add(self, at: int, actor: str, action: str, job: str, detail: str) -> None:
        entry = {
            "seq": len(self.entries) + 1,
            "at": at,
            "actor": actor,
            "action": action,
            "job": job,
            "detail": detail,
            "prev": self.entries[-1]["hash"] if self.entries else "0" * 64,
        }
        entry["hash"] = self.digest(entry)
        self.entries.append(entry)

    @classmethod
    def verify(cls, entries: list[dict]) -> dict:
        prev = "0" * 64
        for i, e in enumerate(entries, 1):
            if e["seq"] != i or e["prev"] != prev or cls.digest(e) != e["hash"]:
                return {"ok": False, "checked": i, "broken_at": i}
            prev = e["hash"]
        return {"ok": True, "checked": len(entries), "broken_at": None}


# (idempotency key, partner, seed, transform, fault)
SAMPLE = [
    ("p1-0001", "photo-app", 1003, "original", ""),
    ("p1-0002", "photo-app", 1010, "recompressed", ""),
    ("p1-0003", "photo-app", 5001, "original", ""),
    ("p2-0001", "file-host", 1021, "watermarked", "flaky"),
    ("p2-0002", "file-host", 5002, "recompressed", ""),
    ("p2-0003", "file-host", 1033, "brightened", ""),
    ("p1-0002", "photo-app", 1010, "recompressed", ""),
    ("p3-0001", "chat-app", 5003, "original", "corrupt"),
    ("p3-0002", "chat-app", 1042, "resized", "outage"),
    ("p3-0003", "chat-app", 1057, "mirrored", ""),
]


class Workspace:
    def __init__(self, known: hashing.KnownList):
        self.known = known
        self.now = 0
        self.jobs: dict[str, Job] = {}
        self.keys: dict[tuple[str, str], str] = {}
        self.audit = AuditLog()
        self.duplicates = 0
        self.outage_cleared = False

    def submit(self, key: str, partner: str, seed: int, transform: str, fault: str = "") -> Job:
        if transform not in hashing.TRANSFORMS:
            raise Refused("unknown transform")
        seen = self.keys.get((partner, key))
        if seen:
            self.duplicates += 1
            self.audit.add(self.now, partner, "duplicate delivery ignored", seen, f"key {key}")
            return self.jobs[seen]
        if len(self.jobs) >= 60:
            raise Refused("this demo workspace is full; press Reset")
        known = f"K-{seed - 1000:04d}" in self.known.items
        source = f"{'copy of listed' if known else 'unlisted'} pattern, {transform}"
        job = Job(f"U-{len(self.jobs) + 1:03d}", key, partner, source, seed, transform, fault,
                  run_at=self.now)
        self.jobs[job.id] = job
        self.keys[(partner, key)] = job.id
        self.audit.add(self.now, partner, "received", job.id, f"key {key}")
        return job

    def image(self, job: Job) -> hashing.Image:
        return hashing.TRANSFORMS[job.transform](hashing.pattern(job.seed))

    def _attempt(self, job: Job) -> dict:
        if job.fault == "corrupt":
            raise Permanent("file will not decode: truncated data")
        if job.fault == "flaky" and job.attempts <= 2:
            raise Transient("hash service timed out")
        if job.fault == "outage" and not self.outage_cleared:
            raise Transient("storage returned 503")
        return self.known.match(self.image(job))

    def drain(self) -> None:
        """Run every waiting job, jumping the clock to each retry time."""
        while True:
            waiting = [j for j in self.jobs.values() if j.state == "waiting"]
            if not waiting:
                return
            job = min(waiting, key=lambda j: (j.run_at, j.id))
            self.now = max(self.now + 1, job.run_at)
            job.attempts += 1
            try:
                result = self._attempt(job)
            except Permanent as e:
                self._dead(job, str(e), "not retryable")
            except Transient as e:
                if job.attempts >= MAX_ATTEMPTS:
                    self._dead(job, str(e), f"gave up after {job.attempts} attempts")
                else:
                    delay = BACKOFF_S ** job.attempts
                    job.run_at = self.now + delay
                    job.errors.append(f"attempt {job.attempts}: {e}; retry in {delay}s")
                    self.audit.add(self.now, "worker", "retry scheduled", job.id,
                                   f"{e}; in {delay}s")
            else:
                job.result = result
                if result["kind"] == "none":
                    job.state = "cleared"
                    self.audit.add(self.now, "matcher", "no match", job.id,
                                   f"compared {result['compared']} of {result['listed']}")
                else:
                    job.state = "review"
                    self.audit.add(
                        self.now, "matcher", f"{result['kind']} match, sent to review", job.id,
                        f"{result['known']} distance {result['distance']}")

    def _dead(self, job: Job, error: str, why: str) -> None:
        job.state = "dead"
        job.errors.append(f"attempt {job.attempts}: {error}; {why}")
        self.audit.add(self.now, "worker", "moved to dead letter", job.id, f"{error}; {why}")

    def replay(self, job_id: str) -> Job:
        job = self._job(job_id)
        if job.state != "dead":
            raise Refused("only a dead-letter job can be replayed")
        if job.fault == "outage":
            self.outage_cleared = True
        job.state, job.attempts, job.run_at = "waiting", 0, self.now
        self.audit.add(self.now, "operator", "replayed from dead letter", job.id, "")
        self.drain()
        return job

    def review_queue(self) -> list[Job]:
        open_jobs = [j for j in self.jobs.values() if j.state == "review"]
        return sorted(open_jobs, key=lambda j: (j.result["priority"], j.result["distance"], j.id))

    def _held_by_other(self, job: Job, reviewer: str) -> bool:
        return bool(job.reviewer and job.reviewer != reviewer and job.lease_until > self.now)

    def claim(self, job_id: str, reviewer: str) -> Job:
        job = self._job(job_id)
        if job.state != "review":
            raise Refused(f"{job.id} is not waiting for review")
        if self._held_by_other(job, reviewer):
            self.audit.add(self.now, reviewer, "claim refused", job.id, f"held by {job.reviewer}")
            raise Refused(f"{job.id} is held by {job.reviewer} for another "
                          f"{job.lease_until - self.now}s")
        self.now += 1
        job.reviewer, job.lease_until = reviewer, self.now + LEASE_S
        self.audit.add(self.now, reviewer, "claimed", job.id, f"lease {LEASE_S}s")
        return job

    def decide(self, job_id: str, reviewer: str, verdict: str, reason: str) -> Job:
        job = self._job(job_id)
        if job.state != "review":
            raise Refused(f"{job.id} is not waiting for review")
        if job.reviewer != reviewer or job.lease_until <= self.now:
            self.audit.add(self.now, reviewer, "decision refused", job.id, "no live claim")
            raise Refused(f"{reviewer} has no live claim on {job.id}")
        if verdict not in ("confirm", "reject"):
            raise Refused("verdict must be confirm or reject")
        if len(reason.strip()) < 8:
            raise Refused("write a reason of at least 8 characters")
        self.now += 1
        job.state = "confirmed" if verdict == "confirm" else "rejected"
        job.decision = {"by": reviewer, "verdict": verdict, "reason": reason.strip()[:300]}
        self.audit.add(self.now, reviewer, f"{verdict}ed", job.id, job.decision["reason"])
        return job

    def _job(self, job_id: str) -> Job:
        if job_id not in self.jobs:
            raise Refused("no such job")
        return self.jobs[job_id]

    def run_sample(self) -> None:
        for key, partner, seed, transform, fault in SAMPLE:
            self.submit(key, partner, seed, transform, fault)
        self.drain()

    def snapshot(self) -> dict:
        jobs = [asdict(j) for j in self.jobs.values()]
        counts: dict[str, int] = {}
        for j in jobs:
            counts[j["state"]] = counts.get(j["state"], 0) + 1
        return {
            "now": self.now,
            "jobs": jobs,
            "counts": counts,
            "duplicates": self.duplicates,
            "queue": [j.id for j in self.review_queue()],
            "audit": self.audit.entries,
        }
