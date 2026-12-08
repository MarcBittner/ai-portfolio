"""The slice itself: admit, enqueue, work, meter. The Lambda handlers and the local
API both call these functions."""
from __future__ import annotations

import threading
import time
import uuid
from collections import OrderedDict

from llmslice import corpus, guard, router
from llmslice.queue import LocalQueue

DAILY_REQUESTS = 40
DAILY_BUDGET_USD = 0.02
KEEP_JOBS = 500


class Rejected(Exception):
    def __init__(self, status: int, reason: str):
        super().__init__(reason)
        self.status, self.reason = status, reason


class Slice:
    def __init__(self, call=router.gateway_call, queue: LocalQueue | None = None):
        self.call = call
        self.queue = queue or LocalQueue()
        self.jobs: OrderedDict[str, dict] = OrderedDict()
        self.usage: dict[str, dict] = {}
        self.audit: list[dict] = []
        self._lock = threading.Lock()

    def _user(self, user: str) -> dict:
        day = time.strftime("%Y-%m-%d", time.gmtime())
        u = self.usage.get(user)
        if not u or u["day"] != day:
            if len(self.usage) >= 2000:
                self.usage.clear()
            u = self.usage[user] = {"day": day, "requests": 0, "cost_usd": 0.0, "completed": 0, "blocked": 0}
        return u

    def _log(self, event: str, job: str, **kw) -> None:
        self.audit.append({"t": round(time.time(), 3), "event": event, "job": job, **kw})
        del self.audit[:-200]

    def submit(self, user: str, question: str, chaos: str = "", visitor: str = "") -> dict:
        question = question.strip()
        if not question:
            raise Rejected(422, "empty question")
        with self._lock:
            u = self._user(user)
            if u["requests"] >= DAILY_REQUESTS or u["cost_usd"] >= DAILY_BUDGET_USD:
                raise Rejected(429, "daily limit for this user reached")
            u["requests"] += 1
            jid = uuid.uuid4().hex[:10]
            safe, pii = guard.redact(question[:2000])
            job = {"id": jid, "user": user, "question": safe, "pii_redacted": pii, "status": "queued", "trace": [],
                   "cost_usd": 0.0, "chaos": chaos, "visitor": visitor, "created": time.time()}
            self.jobs[jid] = job
            while len(self.jobs) > KEEP_JOBS:
                self.jobs.popitem(last=False)
            hits = guard.inspect(question)
            if hits:
                u["blocked"] += 1
                job.update(status="blocked", rules=hits, answer="This request was stopped by the input filter.")
                job["trace"].append({"step": "filter", "result": "blocked", "detail": ", ".join(hits)})
                self._log("blocked", jid, rules=hits)
                return job
            job["trace"].append({"step": "filter", "result": "passed",
                                 "detail": f"redacted {', '.join(pii)}" if pii else "no rule matched"})
            if not self.queue.send({"job": jid}):
                job.update(status="rejected", answer="The queue is full. Try again shortly.")
                raise Rejected(503, "queue full")
            job["trace"].append({"step": "queue", "result": "sent", "detail": "one message per job"})
            self._log("queued", jid)
            return job

    def work_one(self) -> bool:
        msg = self.queue.receive()
        if not msg:
            return False
        job = self.jobs.get(msg["body"]["job"])
        if not job or job["status"] in ("done", "needs_approval", "abstained"):
            return True
        try:
            self._process(job, msg["receives"])
        except Exception as e:  # noqa: BLE001 - any worker crash must end in redelivery or the DLQ
            job["trace"].append({"step": "worker", "result": f"crashed (receive {msg['receives']})", "detail": str(e)})
            if self.queue.nack(msg):
                job.update(status="dead_letter", answer="Processing failed repeatedly. The message is in the dead-letter queue.")
                job["trace"].append({"step": "queue", "result": "dead-letter", "detail": "alarm would page on depth > 0"})
                self._log("dead_letter", job["id"])
        return True

    def _process(self, job: dict, receives: int) -> None:
        if job["chaos"] == "poison":
            raise RuntimeError("simulated handler bug")
        job["status"] = "working"
        docs = corpus.retrieve(job["question"])
        job["sources"] = [{"id": d["id"], "title": d["title"]} for d in docs]
        job["trace"].append({"step": "retrieve", "result": f"{len(docs)} activities",
                             "detail": ", ".join(d["id"] for d in docs) or "nothing relevant"})
        if not docs:
            job.update(status="abstained", model="none",
                       answer="I do not have an activity for that. No model was called, so this request cost nothing.")
            self._log("abstained", job["id"])
            return
        prompt = router.prompt_for(job["question"], docs)
        answer, model = None, None
        for route in router.pick(job["question"]):
            for attempt in range(1, router.MAX_ATTEMPTS + 1):
                try:
                    if job["chaos"] == "primary_down" and route is router.pick(job["question"])[0]:
                        raise router.ProviderError("simulated outage")
                    out = self.call(route, router.SYSTEM, prompt, job["visitor"])
                except router.ProviderError as e:
                    job["trace"].append({"step": "model", "result": f"{route.name} attempt {attempt} failed", "detail": str(e)})
                    if str(e) in ("rate limit reached", "model busy"):
                        break
                    continue
                in_t = out.get("in_tokens") or router.estimate_tokens(router.SYSTEM + prompt)
                out_t = out.get("out_tokens") or router.estimate_tokens(out["text"])
                self._meter(job, route, in_t, out_t)
                ok = router.guard_output(out["text"], docs)
                job["trace"].append({"step": "model", "result": f"{route.name} replied",
                                     "detail": f"served by {out['tier']} tier; {in_t} in / {out_t} out tokens"})
                job["trace"].append({"step": "check", "result": "grounded" if ok else "rejected",
                                     "detail": "every citation is a retrieved activity" if ok
                                     else "missing or invented citation: reply discarded"})
                if ok:
                    answer, model = out["text"], route.name
                    job.update(tier=out["tier"], tier_label=out.get("label", ""))
                break
            if answer:
                break
        if not answer:
            answer, model = router.template_answer(docs), router.TEMPLATE.name
            job.update(tier="template", tier_label="no model answer passed: fixed template built from the library")
            job["trace"].append({"step": "model", "result": "template fallback", "detail": "deterministic, zero cost"})
        job.update(answer=answer, model=model)
        if "remind" in job["question"].lower():
            job.update(status="needs_approval",
                       action={"tool": "schedule_reminder", "args": {"activity": docs[0]["id"], "when": "tomorrow 17:00"},
                               "state": "proposed"})
            job["trace"].append({"step": "tool", "result": "proposed", "detail": "schedule_reminder waits for a person"})
        else:
            job["status"] = "done"
        self._user(job["user"])["completed"] += 1
        self._log(job["status"], job["id"], model=model, cost_usd=job["cost_usd"], receives=receives)

    def _meter(self, job: dict, route: router.Route, in_t: int, out_t: int) -> None:
        c = router.cost_usd(route, in_t, out_t)
        job["cost_usd"] += c
        job["in_tokens"] = job.get("in_tokens", 0) + in_t
        job["out_tokens"] = job.get("out_tokens", 0) + out_t
        self._user(job["user"])["cost_usd"] += c

    def decide(self, jid: str, approve: bool, user: str) -> dict:
        with self._lock:
            job = self.jobs.get(jid)
            if not job or job["user"] != user:
                raise Rejected(404, "unknown job")
            if job["status"] != "needs_approval":
                raise Rejected(409, "nothing waiting for approval")
            job["action"]["state"] = "executed (simulated)" if approve else "declined"
            job["status"] = "done"
            job["trace"].append({"step": "tool", "result": job["action"]["state"], "detail": "decision recorded"})
            self._log("approved" if approve else "declined", jid)
            return job

    def meter(self, user: str) -> dict:
        u = dict(self._user(user))
        done = u["completed"]
        u["cost_per_completed_usd"] = u["cost_usd"] / done if done else 0.0
        u.update(limit_requests=DAILY_REQUESTS, limit_usd=DAILY_BUDGET_USD,
                 queue_depth=len(self.queue.ready), dead_letters=len(self.queue.dead))
        return u
