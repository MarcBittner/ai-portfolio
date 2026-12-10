"""Agent runs as documents. Every ownership change and every write is one atomic single-document operation."""

from __future__ import annotations

import random
import threading
import time
import uuid
from contextlib import contextmanager

from pymongo import ASCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from . import query

STEPS = ("plan", "query", "act", "report")
TENANTS = ("northwind", "globex")


class WorkerKilled(Exception):
    pass


class Fenced(Exception):
    pass


def seed(db) -> None:
    db.runs.create_index([("status", ASCENDING), ("created_at", ASCENDING)])
    db.records.create_index([("tenant", ASCENDING), ("status", ASCENDING), ("priority", ASCENDING)])
    if db.records.count_documents({}):
        return
    rng = random.Random(7)
    db.records.insert_many(
        {
            "tenant": tenant,
            "status": rng.choice(["open", "open", "closed", "waiting"]),
            "priority": rng.choice(["low", "low", "high", "urgent"]),
            "region": rng.choice(["east", "west", "europe"]),
            "age_days": rng.randint(0, 30),
        }
        for tenant in TENANTS
        for _ in range(300)
    )


class Engine:
    def __init__(self, db, lease_s: float = 3.0, step_s: float = 0.7, planner=query.plan):
        self.db, self.lease_s, self.step_s, self.planner = db, lease_s, step_s, planner
        self.stop = threading.Event()
        self.threads: list[threading.Thread] = []
        seed(db)

    def submit(self, tenant: str, question: str, fault: str = "none") -> str:
        run_id = uuid.uuid4().hex[:10]
        self.db.runs.insert_one({
            "_id": run_id, "tenant": tenant, "question": question, "fault": fault, "fault_fired": False,
            "status": "queued", "fence": 0, "lease": None, "steps": [], "events": [],
            "created_at": time.time(),
        })
        self.event(run_id, "queued", "api")
        return run_id

    def event(self, run_id: str, text: str, who: str) -> None:
        self.db.runs.update_one({"_id": run_id}, {"$push": {"events": {"at": time.time(), "who": who, "text": text}}})

    def claim(self, worker: str):
        """Take the oldest run that is queued or whose owner stopped renewing its lease."""
        now = time.time()
        run = self.db.runs.find_one_and_update(
            {"$or": [{"status": "queued"}, {"status": "running", "lease.until": {"$lt": now}}]},
            {"$set": {"status": "running", "lease": {"owner": worker, "until": now + self.lease_s}},
             "$inc": {"fence": 1}},
            sort=[("created_at", ASCENDING)],
            return_document=ReturnDocument.AFTER,
        )
        if run:
            done = len(run["steps"])
            how = f"claimed with fence {run['fence']}"
            if run["fence"] > 1:
                how += f"; lease had expired, resuming after {done} saved step(s)"
            self.event(run["_id"], how, worker)
        return run

    def owned_update(self, run_id: str, fence: int, change: dict) -> None:
        """A write only lands while the writer's fence is still the newest one."""
        res = self.db.runs.update_one({"_id": run_id, "fence": fence, "status": "running"}, change)
        if not res.matched_count:
            raise Fenced()

    def renew(self, run_id: str, fence: int) -> None:
        self.owned_update(run_id, fence, {"$set": {"lease.until": time.time() + self.lease_s}})

    @contextmanager
    def heartbeat(self, run_id: str, fence: int):
        """Keep the lease while a step runs: a model call can take far longer than the lease."""
        over = threading.Event()

        def beat():
            while not over.wait(max(self.lease_s / 4, 0.05)):
                try:
                    self.renew(run_id, fence)
                except Fenced:
                    return

        thread = threading.Thread(target=beat, daemon=True)
        thread.start()
        try:
            yield
        finally:
            over.set()
            thread.join()

    def fire(self, run: dict, fault: str) -> bool:
        if run["fault"] != fault:
            return False
        res = self.db.runs.update_one({"_id": run["_id"], "fault_fired": False}, {"$set": {"fault_fired": True}})
        return bool(res.modified_count)

    def execute(self, run: dict, worker: str, sleep=time.sleep) -> None:
        run_id, fence = run["_id"], run["fence"]
        saved = {s["name"]: s["output"] for s in run["steps"]}
        try:
            for name in STEPS:
                if name in saved:
                    self.event(run_id, f"{name}: replayed from checkpoint, not run again", worker)
                    continue
                self.renew(run_id, fence)
                with self.heartbeat(run_id, fence):
                    sleep(self.step_s)
                    output = getattr(self, f"step_{name}")(run, saved)
                if name == "act" and self.fire(run, "kill"):
                    self.event(run_id, "WORKER KILLED after the ticket was written, before the checkpoint", worker)
                    raise WorkerKilled()
                if name == "query" and self.fire(run, "pause"):
                    self.event(run_id, "WORKER FROZE (long pause): lease is no longer renewed", worker)
                    sleep(self.lease_s + 4 * self.step_s + 1.5)
                    self.event(run_id, f"woke up, still believes it owns the run (fence {fence})", worker)
                self.owned_update(run_id, fence, {"$push": {"steps": {
                    "name": name, "output": output, "worker": worker, "fence": fence}}})
                saved[name] = output
                self.event(run_id, f"{name}: checkpointed", worker)
            self.owned_update(run_id, fence, {"$set": {"status": "done", "lease": None, "finished_at": time.time()}})
            self.event(run_id, "done", worker)
        except Fenced:
            self.event(run_id, f"WRITE REJECTED: fence {fence} is stale, another worker owns this run", worker)

    def step_plan(self, run, saved):
        return self.planner(run["question"], visitor=run["_id"])

    def step_query(self, run, saved):
        plan = saved["plan"]
        checked = query.validate(plan)
        # tenant is set here, after validation, so no proposal can widen it
        match = {**checked["filter"], "tenant": run["tenant"]}
        rows = self.db.records.aggregate([
            {"$match": match},
            {"$group": {"_id": f"${checked['group_by']}", "n": {"$sum": 1}}},
        ])
        groups = {r["_id"]: r["n"] for r in rows}
        return {"match": match, "groups": dict(sorted(groups.items())), "total": sum(groups.values())}

    def step_act(self, run, saved):
        key = f"{run['_id']}:act"
        try:
            self.db.tickets.insert_one({
                "_id": key, "tenant": run["tenant"], "title": f"Follow up on {saved['query']['total']} records",
                "created_at": time.time()})
        except DuplicateKeyError:
            self.event(run["_id"], "act: ticket already exists under this key, not created twice", "mongodb")
        return {"ticket": key}

    def step_report(self, run, saved):
        q = saved["query"]
        parts = ", ".join(f"{k} {v}" for k, v in q["groups"].items()) or "none"
        text = f"{q['total']} matching records for {run['tenant']} ({parts}). Ticket {saved['act']['ticket']}."
        return {"text": text}

    def view(self, run_id: str):
        run = self.db.runs.find_one({"_id": run_id})
        if run:
            run["tickets"] = self.db.tickets.count_documents({"_id": f"{run_id}:act"})
        return run

    def worker_loop(self, slot: int) -> None:
        life = 1
        while not self.stop.is_set():
            worker = f"worker-{slot}.{life}"
            try:
                run = self.claim(worker)
                if run:
                    self.execute(run, worker)
                else:
                    self.stop.wait(0.25)
            except WorkerKilled:
                self.stop.wait(self.lease_s + 2)
                life += 1
            except Exception as exc:  # noqa: BLE001 - a worker must outlive a database blip
                print(f"{worker}: {exc!r}", flush=True)
                self.stop.wait(1)

    def start(self, n: int = 3) -> None:
        for slot in range(1, n + 1):
            thread = threading.Thread(target=self.worker_loop, args=(slot,), daemon=True)
            thread.start()
            self.threads.append(thread)
