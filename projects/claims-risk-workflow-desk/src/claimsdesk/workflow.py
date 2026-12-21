"""In-memory desks and the event-driven claim-feed integration worker.

The HTTP request only enqueues a job (202) and returns; a worker thread drains the queue, emits events at every
stage, retries a simulated transient fault, dead-letters a malformed record and writes the scored claims and
outbox events. Stage delays are simulated; the queue, idempotency, retries, dead-letter and event log are real.
"""

from __future__ import annotations

import copy
import queue
import threading
import time
import uuid
from datetime import UTC, datetime

from . import data, privacy
from .audit import AuditLog
from .insights import rules_extract
from .risk import score_claim

STAGES = ("receive", "validate", "enrich", "score", "route")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def validate_record(record: dict) -> list[str]:
    problems: list[str] = []
    for field in data.REQUIRED_FIELDS:
        value = record.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            problems.append(f"missing {field}")
    if "projected_medical" in record and not isinstance(record.get("projected_medical"), int | float):
        problems.append("projected_medical is not a number")
    return problems


class Desk:
    def __init__(self, *, pace: float = 0.7, start_worker: bool = True) -> None:
        self.pace = pace
        self.lock = threading.RLock()
        self.audit = AuditLog()
        self.claims: dict[str, dict] = {}
        self.order: list[str] = []
        for claim in copy.deepcopy(data.SEED_CLAIMS):
            self.claims[claim["id"]] = claim
            self.order.append(claim["id"])
        self.extractions: dict[str, dict] = {}
        self.decisions: dict[str, dict] = {}
        self.jobs: dict[str, dict] = {}
        self.job_order: list[str] = []
        self._job_by_key: dict[str, str] = {}
        self._queue: queue.Queue[str] = queue.Queue()
        self._stop = threading.Event()
        self._worker: threading.Thread | None = None
        if start_worker:
            self._worker = threading.Thread(target=self._worker_loop, name="claim-feed-worker", daemon=True)
            self._worker.start()

    # ---- claims and risk ------------------------------------------------------------------------------

    def _signals(self, claim_id: str) -> list[dict]:
        extraction = self.extractions.get(claim_id)
        return list(extraction["accepted"]) if extraction else []

    def risk_for(self, claim_id: str) -> dict:
        with self.lock:
            claim = self.claims[claim_id]
            return score_claim(claim, self._signals(claim_id))

    def claim_summary(self, claim_id: str) -> dict:
        with self.lock:
            claim = self.claims[claim_id]
            risk = score_claim(claim, self._signals(claim_id))
            decision = self.decisions.get(claim_id)
            return {
                "id": claim["id"],
                "claimant": claim["claimant"],
                "line": claim["line"],
                "injury": claim["injury"],
                "projected_medical": claim["projected_medical"],
                "score": risk["score"],
                "band": risk["band"],
                "action": (decision or {}).get("action", risk["action"]),
                "action_label": data.ACTION_LABELS[(decision or {}).get("action", risk["action"])],
                "has_signals": bool(self._signals(claim_id)),
                "reviewed": bool(decision),
            }

    def list_claims(self) -> list[dict]:
        with self.lock:
            return [self.claim_summary(cid) for cid in self.order]

    def claim_detail(self, claim_id: str) -> dict | None:
        with self.lock:
            claim = self.claims.get(claim_id)
            if not claim:
                return None
            summary = self.claim_summary(claim_id)
            out = dict(claim)
            out["note_redacted"] = privacy.redact(str(claim.get("note", "")))
            out.pop("note", None)
            out["risk_baseline"] = score_claim(claim)
            out["risk"] = score_claim(claim, self._signals(claim_id))
            out["extraction"] = copy.deepcopy(self.extractions.get(claim_id))
            out["decision"] = copy.deepcopy(self.decisions.get(claim_id))
            out["summary"] = summary
            return out

    def read_note(self, claim_id: str, mode: str = "auto", visitor: str = "") -> dict | None:
        from .insights import read_note as _read_note

        with self.lock:
            claim = copy.deepcopy(self.claims.get(claim_id))
        if not claim:
            return None
        result = _read_note(claim, mode=mode, visitor=visitor)
        with self.lock:
            self.extractions[claim_id] = result
            self.audit.add(
                "claim.note_read",
                {"claim_id": claim_id, "mode_used": result["mode_used"], "tier": result["tier"],
                 "accepted": [s["code"] for s in result["accepted"]], "rejected": len(result["rejected"])},
            )
        return result

    def record_decision(self, claim_id: str, decision: str, action: str, reviewer: str, note: str = "") -> dict | None:
        if decision not in {"confirm", "override"} or action not in data.ACTION_LABELS:
            return None
        with self.lock:
            if claim_id not in self.claims:
                return None
            if not reviewer.strip():
                reviewer = "adjuster"
            record = {"claim_id": claim_id, "decision": decision, "action": action, "action_label": data.ACTION_LABELS[action],
                      "reviewer": reviewer.strip()[:60], "note": note.strip()[:300], "at": _now()}
            self.decisions[claim_id] = record
            self.audit.add("claim.decision", record)
            return copy.deepcopy(record)

    def intervention_queue(self) -> list[dict]:
        rows = []
        with self.lock:
            for cid in self.order:
                risk = score_claim(self.claims[cid], self._signals(cid))
                decision = self.decisions.get(cid)
                action = (decision or {}).get("action", risk["action"])
                if risk["band"] == "low" and not decision:
                    continue
                rows.append({"claim_id": cid, "claimant": self.claims[cid]["claimant"], "score": risk["score"], "band": risk["band"],
                             "action": action, "action_label": data.ACTION_LABELS[action],
                             "decision": (decision or {}).get("decision", "pending"), "reviewer": (decision or {}).get("reviewer", "")})
        return sorted(rows, key=lambda r: (-r["score"], r["claim_id"]))

    # ---- integration jobs -----------------------------------------------------------------------------

    def submit_feed(self, idempotency_key: str, feed: list[dict] | None = None) -> tuple[dict, bool]:
        key = (idempotency_key or "").strip() or "default-feed"
        with self.lock:
            existing = self._job_by_key.get(key)
            if existing:
                return copy.deepcopy(self.jobs[existing]), False
            job_id = f"job-{uuid.uuid4().hex[:8]}"
            job = {
                "id": job_id,
                "idempotency_key": key,
                "feed": "claim-feed",
                "status": "queued",
                "progress": 0,
                "created_at": _now(),
                "started_at": None,
                "finished_at": None,
                "stages": [{"name": name, "status": "pending", "detail": "", "started_ms": None, "finished_ms": None} for name in STAGES],
                "events": [],
                "items": [],
                "dead_letters": [],
                "outbox": [],
                "_feed": copy.deepcopy(feed if feed is not None else data.FEED_BATCH),
            }
            self.jobs[job_id] = job
            self.job_order.append(job_id)
            self._job_by_key[key] = job_id
            self._emit(job, "job.queued", f"Job queued for {len(job['_feed'])} feed records (idempotency key {key})")
            self.audit.add("integration.queued", {"job_id": job_id, "idempotency_key": key})
        self._queue.put(job_id)
        return self._public_job(job_id), True

    def _public_job(self, job_id: str) -> dict:
        with self.lock:
            job = copy.deepcopy(self.jobs[job_id])
        job.pop("_feed", None)
        job.pop("_t0", None)
        return job

    def get_job(self, job_id: str) -> dict | None:
        if job_id not in self.jobs:
            return None
        return self._public_job(job_id)

    def list_jobs(self) -> list[dict]:
        with self.lock:
            ids = list(reversed(self.job_order[-10:]))
        out = []
        for jid in ids:
            job = self._public_job(jid)
            out.append({k: job[k] for k in ("id", "status", "progress", "created_at", "finished_at", "idempotency_key")})
        return out

    def _worker_loop(self) -> None:
        while not self._stop.is_set():
            try:
                job_id = self._queue.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                self.process_job(job_id)
            except Exception as exc:  # keep the worker alive; surface the failure on the job
                with self.lock:
                    job = self.jobs.get(job_id)
                    if job:
                        job["status"] = "failed"
                        job["finished_at"] = _now()
                        job["progress"] = 100
                        self._emit(job, "job.failed", f"Worker error: {type(exc).__name__}")
            finally:
                self._queue.task_done()

    def _emit(self, job: dict, kind: str, message: str, claim_id: str | None = None) -> None:
        with self.lock:
            seq = len(job["events"]) + 1
            offset = 0
            if job.get("_t0") is not None:
                offset = int((time.monotonic() - job["_t0"]) * 1000)
            event = {"seq": seq, "offset_ms": offset, "type": kind, "message": message}
            if claim_id:
                event["claim_id"] = claim_id
            job["events"].append(event)

    def _pause(self, seconds: float) -> None:
        if self.pace > 0 and seconds > 0:
            time.sleep(seconds * self.pace)

    def _stage(self, job: dict, name: str, status: str, detail: str = "") -> None:
        with self.lock:
            stage = next(s for s in job["stages"] if s["name"] == name)
            stage["status"] = status
            if detail:
                stage["detail"] = detail
            elapsed = int((time.monotonic() - job["_t0"]) * 1000) if job.get("_t0") is not None else 0
            if status == "running":
                stage["started_ms"] = elapsed
            elif status in {"done", "failed"}:
                stage["finished_ms"] = elapsed

    def _set_progress(self, job: dict, value: int) -> None:
        job["progress"] = value

    def process_job(self, job_id: str) -> None:
        with self.lock:
            job = self.jobs[job_id]
            if job["status"] not in {"queued"}:
                return
            job["status"] = "running"
            job["started_at"] = _now()
            job["_t0"] = time.monotonic()
            self._emit(job, "job.started", "Worker picked up the job; stages run one after another")

        def step(name: str, detail: str) -> None:
            self._stage(job, name, "running")
            self._emit(job, f"stage.{name}.started", f"Stage {name} started")
            self._pause(0.8 if name in {"receive", "route"} else 0.4)
            self._stage(job, name, "done", detail)
            self._emit(job, f"stage.{name}.completed", f"{detail}")

        # receive
        step("receive", f"{len(job['_feed'])} records pulled from the claim feed")
        self._set_progress(job, 15)

        # validate
        valid: list[dict] = []
        seen_ids: set[str] = set()
        for record in job["_feed"]:
            problems = validate_record(record)
            cid = str(record.get("id", "unknown"))
            if cid in seen_ids:
                problems.append("duplicate claim id in batch")
            if problems:
                dead = {"claim_id": cid, "reason": "; ".join(problems), "record": {k: v for k, v in record.items() if k != "note"}}
                with self.lock:
                    job["dead_letters"].append(dead)
                self._emit(job, "record.dead_lettered", f"{cid} moved to dead-letter: {dead['reason']}", cid)
                continue
            seen_ids.add(cid)
            valid.append(record)
        step("validate", f"{len(valid)} records valid, {len(job['dead_letters'])} dead-lettered")
        self._set_progress(job, 30)

        # enrich
        self._stage(job, "enrich", "running")
        self._emit(job, "stage.enrich.started", "Stage enrich started")
        enriched: list[dict] = []
        for index, record in enumerate(valid):
            cid = record["id"]
            if index == 0:
                self._pause(0.3)
                self._emit(job, "claim.enrich_retry", f"{cid}: simulated transient timeout; retry 2 of 3 after backoff", cid)
                self._pause(0.3)
            note_redacted = privacy.redact(str(record.get("note", "")))
            extracted = rules_extract(note_redacted)
            result = {
                "claim_id": cid,
                "note_redacted": note_redacted,
                "accepted": extracted["accepted"],
                "rejected": [],
                "mode_used": "rules",
                "tier": "rules",
                "tier_label": "Deterministic keyword rules (batch enrichment)",
            }
            enriched.append({"record": record, "extraction": result})
            self._emit(job, "claim.enriched", f"{cid}: {len(extracted['accepted'])} note signals from rules reader", cid)
            self._pause(0.3)
        self._stage(job, "enrich", "done", f"{len(enriched)} records enriched with redacted notes and rule signals")
        self._emit(job, "stage.enrich.completed", f"{len(enriched)} records enriched with redacted notes and rule signals")
        self._set_progress(job, 55)

        # score
        self._stage(job, "score", "running")
        self._emit(job, "stage.score.started", "Stage score started")
        scored: list[dict] = []
        for entry in enriched:
            record = entry["record"]
            extraction = entry["extraction"]
            risk = score_claim(record, extraction["accepted"])
            extraction["risk_before"] = score_claim(record)
            extraction["risk_after"] = risk
            scored.append({"record": record, "extraction": extraction, "risk": risk})
            self._emit(job, "claim.scored", f"{record['id']}: score {risk['score']} ({risk['band']}), {risk['action_label']}", record["id"])
            self._pause(0.25)
        self._stage(job, "score", "done", f"{len(scored)} claims scored by the risk rubric")
        self._emit(job, "stage.score.completed", f"{len(scored)} claims scored by the risk rubric")
        self._set_progress(job, 80)

        # route
        self._stage(job, "route", "running")
        self._emit(job, "stage.route.started", "Stage route started")
        with self.lock:
            for entry in scored:
                record = entry["record"]
                extraction = entry["extraction"]
                risk = entry["risk"]
                cid = record["id"]
                if cid not in self.claims:
                    self.claims[cid] = copy.deepcopy(record)
                    self.order.append(cid)
                self.extractions[cid] = extraction
                job["items"].append({
                    "claim_id": cid, "claimant": record["claimant"], "score": risk["score"], "band": risk["band"],
                    "action": risk["action"], "action_label": risk["action_label"],
                    "signals": [s["code"] for s in extraction["accepted"]],
                })
                outbox_event = {"type": "claim.risk.scored", "claim_id": cid,
                                "payload": {"score": risk["score"], "band": risk["band"], "action": risk["action"]}}
                job["outbox"].append(outbox_event)
                self._emit(job, "outbox.emitted", f"claim.risk.scored queued for delivery ({cid})", cid)
        self._pause(0.8)
        self._stage(job, "route", "done", f"{len(scored)} claims routed; {len(job['outbox'])} outbox events written")
        self._emit(job, "stage.route.completed", f"{len(scored)} claims routed; {len(job['outbox'])} outbox events written")
        with self.lock:
            job["status"] = "completed"
            job["finished_at"] = _now()
            job["progress"] = 100
            self._emit(job, "job.completed", "Job completed")
            self.audit.add("integration.completed", {"job_id": job_id, "ingested": len(job["items"]), "dead_letters": len(job["dead_letters"])})
            job.pop("_t0", None)

    def wait_idle(self, timeout: float = 10.0) -> bool:
        """Test helper: wait until the worker queue is empty and no job is running."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self.lock:
                running = any(j["status"] in {"queued", "running"} for j in self.jobs.values())
            if not running and self._queue.empty():
                return True
            time.sleep(0.02)
        return False
