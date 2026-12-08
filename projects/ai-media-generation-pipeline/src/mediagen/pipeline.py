"""The async job pipeline: priority queue, bounded workers, per-provider concurrency,
retry with exponential backoff, a circuit breaker per provider, and a fallback chain that
degrades honestly (the output is marked degraded and the UI says so)."""

import asyncio
import copy
import time

from mediagen import providers as pv
from mediagen.store import Store

MAX_ATTEMPTS = 3
BACKOFF_MS = (250, 700)
BREAKER_OPEN_AFTER = 3
BREAKER_PROBE_AFTER_SKIPS = 4
BREAKER_PROBE_AFTER_S = 15.0


class Breaker:
    def __init__(self):
        self.fails = 0
        self.state = "closed"
        self.skips = 0
        self.opened_at = 0.0

    def allow(self) -> bool:
        if self.state == "closed":
            return True
        self.skips += 1
        if self.skips >= BREAKER_PROBE_AFTER_SKIPS or time.monotonic() - self.opened_at > BREAKER_PROBE_AFTER_S:
            self.state, self.skips = "half-open", 0
            return True
        return False

    def ok(self) -> None:
        self.fails, self.state = 0, "closed"

    def fail(self) -> None:
        self.fails += 1
        if self.state == "half-open" or self.fails >= BREAKER_OPEN_AFTER:
            self.state, self.skips, self.opened_at = "open", 0, time.monotonic()


class Pipeline:
    def __init__(self, store: Store, speed: float = 1.0, workers: int = 4):
        self.store = store
        self.speed = speed
        self.n_workers = workers
        self.specs = copy.deepcopy(pv.PROVIDERS)
        self.breakers = {n: Breaker() for n in self.specs}
        self.sems = {n: asyncio.Semaphore(s.max_parallel) for n, s in self.specs.items()}
        self.q: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self.tasks: list[asyncio.Task] = []
        self.subs: list[tuple[str, asyncio.Queue]] = []
        self.inflight = 0
        self.cancelled: set[str] = set()
        self._seq = 0

    def start(self) -> None:
        self.tasks = [asyncio.create_task(self._worker()) for _ in range(self.n_workers)]

    async def stop(self) -> None:
        for t in self.tasks:
            t.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)

    def subscribe(self, ws: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        self.subs.append((ws, q))
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self.subs = [(w, s) for w, s in self.subs if s is not q]

    def emit(self, ws: str, job_id: str, kind: str, msg: str) -> None:
        ev = self.store.event(ws, job_id, kind, msg)
        ev["job"] = self.job_view(job_id)
        for w, q in self.subs:
            if w == ws and not q.full():
                q.put_nowait(ev)

    def job_view(self, job_id: str) -> dict:
        j = self.store.one("SELECT * FROM jobs WHERE id=?", (job_id,)) or {}
        return {
            k: j.get(k)
            for k in (
                "id",
                "shot_id",
                "status",
                "provider",
                "degraded",
                "attempts",
                "retries",
                "cost_cents",
                "output_id",
                "error",
            )
        }

    def enqueue(self, job_id: str, priority: int = 5) -> None:
        self._seq += 1
        self.q.put_nowait((priority, self._seq, job_id))

    def cancel(self, job_id: str) -> None:
        self.cancelled.add(job_id)

    async def _worker(self) -> None:
        while True:
            _, _, job_id = await self.q.get()
            self.inflight += 1
            try:
                await self._run(job_id)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # a worker must survive any single job
                self.store.x("UPDATE jobs SET status='failed', error=? WHERE id=?", (repr(exc), job_id))
            finally:
                self.inflight -= 1
                self.q.task_done()

    async def _run(self, job_id: str) -> None:
        s = self.store
        job = s.one("SELECT * FROM jobs WHERE id=?", (job_id,))
        if not job or job["status"] != "queued":
            return
        shot = s.one("SELECT * FROM shots WHERE id=?", (job["shot_id"],))
        ws = job["ws"]
        speed = 0.0 if job["fast"] else self.speed
        s.x("UPDATE jobs SET status='running' WHERE id=?", (job_id,))
        self.emit(ws, job_id, "running", f"started ({shot['kind']} shot)")
        chain = pv.CHAINS[shot["kind"]]
        version = (s.one("SELECT COUNT(*) AS c FROM outputs WHERE job_id=?", (job_id,)) or {"c": 0})["c"] + 1
        for rank, name in enumerate(chain):
            spec, br = self.specs[name], self.breakers[name]
            if not br.allow():
                self.emit(ws, job_id, "skip", f"{name}: circuit open, skipped")
                continue
            for attempt in range(1, MAX_ATTEMPTS + 1):
                if job_id in self.cancelled:
                    return self._finish_cancel(ws, job_id)
                s.x("UPDATE jobs SET attempts=attempts+1 WHERE id=?", (job_id,))
                tried = s.one("SELECT attempts AS a FROM jobs WHERE id=?", (job_id,))["a"]
                try:
                    async with self.sems[name]:
                        res = await pv.generate(spec, job_id, shot, tried, speed)
                except pv.Retryable as exc:
                    br.fail()
                    s.x(
                        "INSERT INTO attempts(ws,job_id,provider,ok,latency_ms,error,ts) VALUES(?,?,?,?,?,?,?)",
                        (ws, job_id, name, 0, pv.latency_ms(spec, job_id, tried), str(exc), time.time()),
                    )
                    last = attempt == MAX_ATTEMPTS or br.state == "open"
                    if last:
                        self.emit(ws, job_id, "fail", f"{name}: {exc}; giving up on this provider")
                        break
                    s.x("UPDATE jobs SET retries=retries+1 WHERE id=?", (job_id,))
                    delay = BACKOFF_MS[min(attempt - 1, len(BACKOFF_MS) - 1)]
                    self.emit(ws, job_id, "retry", f"{name}: {exc}; retry {attempt} in {delay} ms")
                    await asyncio.sleep(delay / 1000 * speed)
                    continue
                br.ok()
                s.x(
                    "INSERT INTO attempts(ws,job_id,provider,ok,latency_ms,error,ts) VALUES(?,?,?,?,?,?,?)",
                    (ws, job_id, name, 1, res["latency_ms"], None, time.time()),
                )
                degraded = rank > 0
                out = {
                    "id": s.next_id("out"),
                    "version": version,
                    "degraded": degraded,
                    **res,
                    "svg": pv.render(shot, name, degraded, f"{job_id}:v{version}"),
                }
                if job_id in self.cancelled:
                    return self._finish_cancel(ws, job_id)
                if s.settle(job_id, out):
                    note = " (degraded: fallback provider)" if degraded else ""
                    self.emit(ws, job_id, "done", f"{name} ok in {res['latency_ms']} ms, {res['cost_cents']}c{note}")
                return
        s.x(
            "UPDATE jobs SET status='failed', error=?, finished=? WHERE id=?",
            ("every provider in the chain failed", time.time(), job_id),
        )
        self.emit(ws, job_id, "failed", "every provider in the chain failed")

    def _finish_cancel(self, ws: str, job_id: str) -> None:
        self.cancelled.discard(job_id)
        self.store.x("UPDATE jobs SET status='cancelled', finished=? WHERE id=?", (time.time(), job_id))
        self.emit(ws, job_id, "cancelled", "cancelled")

    async def drain(self) -> None:
        await self.q.join()

    def metrics(self, ws: str | None = None) -> dict:
        s = self.store
        where, args = ("WHERE ws=?", (ws,)) if ws else ("", ())
        counts = {
            r["status"]: r["c"] for r in s.q(f"SELECT status, COUNT(*) AS c FROM jobs {where} GROUP BY status", args)
        }
        prov = {}
        for name in self.specs:
            rows = s.q(
                f"SELECT ok, latency_ms FROM attempts {where + ' AND' if where else 'WHERE'} provider=?", (*args, name)
            )
            lat = sorted(r["latency_ms"] for r in rows if r["ok"])
            n_ok = sum(r["ok"] for r in rows)
            prov[name] = {
                "attempts": len(rows),
                "ok": n_ok,
                "failed": len(rows) - n_ok,
                "p50_ms": pct(lat, 50),
                "p95_ms": pct(lat, 95),
                "breaker": self.breakers[name].state,
                "chaos": self.specs[name].chaos,
            }
        spent = s.one(f"SELECT COALESCE(SUM(cost_cents),0) AS c FROM jobs {where}", args)["c"]
        retries = s.one(f"SELECT COALESCE(SUM(retries),0) AS c FROM jobs {where}", args)["c"]
        degraded = s.one(
            f"SELECT COUNT(*) AS c FROM jobs {where + ' AND' if where else 'WHERE'} degraded=1 AND status='succeeded'",
            args,
        )["c"]
        return {
            "queue_depth": self.q.qsize(),
            "in_flight": self.inflight,
            "jobs": counts,
            "cost_cents": spent,
            "retries": retries,
            "degraded": degraded,
            "providers": prov,
        }


def pct(vals: list[int], p: int) -> int | None:
    if not vals:
        return None
    return vals[min(len(vals) - 1, round(p / 100 * (len(vals) - 1)))]
