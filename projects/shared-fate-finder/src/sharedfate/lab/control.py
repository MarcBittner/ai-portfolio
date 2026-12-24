"""Runs the lab: starts the processes, breaks one part, measures the others, cuts and goes back.

One thing at a time for all visitors. What a visitor sees as a number is always counted by the load
generator from real requests.
"""

import asyncio
import contextlib
import json
import logging
import os
import sys
import threading
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from . import database
from .wire import ask

log = logging.getLogger("sharedfate.lab")

AREAS = {
    "signin": "Sign-in", "therapists": "Find a therapist", "appointments": "Booking", "notes": "Notes",
    "claims": "Claims", "payouts": "Payouts",
}
# Area to the outside server that gets slow, and how long that server then keeps each caller waiting.
SLOW = {"signin": ("texts", 25), "therapists": ("places", 25), "notes": ("writer", 25), "claims": ("insurer", 3),
        "payouts": ("bank", 25)}
PROCESSES = 4
POOL = 5
LEAD_IN = 6.0  # A pool needs time to fill. Requests due before this are shown live and not counted.
SINGLE = 20.0
IN_GRID = 13.0
RUSH_SECONDS = 9.0
RUSH_RATE = 140
READY_WITHIN = 6.0
IDLE_AFTER = 90.0
FORGET_AFTER = 300.0


class Busy(Exception):
    pass


class CutFailed(Exception):
    pass


@dataclass
class Worker:
    name: str
    pid: int
    port: int
    gauge: dict = field(default_factory=dict)
    seen: float = 0.0


@dataclass
class Slice:
    areas: list[str]
    workers: list[str]


@dataclass
class Task:
    what: str
    by: str
    started: float
    seconds: float
    step: str = ""


def share(row: dict) -> float | None:
    return round(row["good"] / row["sent"], 3) if row["sent"] else None


def percentile(values: list[float], q: float) -> float | None:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))] if ordered else None


class Lab:
    def __init__(self, url: str):
        self.url = url
        self.workers: dict[str, Worker] = {}
        self.slices: list[Slice] = []
        self.count = 0
        self.task: Task | None = None
        self.job: asyncio.Task | None = None
        self.status = "starting"
        self.error = ""
        self.ports: dict = {}
        self.pids: dict[str, int] = {}
        self.nursery: asyncio.subprocess.Process | None = None
        self.waiting: dict[str, asyncio.Future] = {}
        self.seen = time.monotonic()
        self.paused = False
        self.restarts = 0
        self.most_processes = 0
        self.closing = False
        self.background: set[asyncio.Task] = set()
        self.forget()

    def forget(self) -> None:
        self.grids: dict[str, dict] = {"one": {}, "slices": {}}
        self.live: dict | None = None
        self.last: dict | None = None
        self.move: dict | None = None
        self.migrations: dict[str, dict] = {}
        self.costs: dict[str, dict] = {}

    # --- processes ----------------------------------------------------------------------------

    @property
    def layout(self) -> str:
        return "one" if len(self.slices) < 2 else "slices"

    async def start(self) -> None:
        loop = asyncio.get_running_loop()
        lab = self

        class Gauges(asyncio.DatagramProtocol):
            def datagram_received(self, data, addr):
                gauge = json.loads(data)
                worker = lab.workers.get(gauge["name"])
                if worker and worker.pid == gauge["pid"]:
                    worker.gauge, worker.seen = gauge, time.monotonic()

        self.udp, _ = await loop.create_datagram_endpoint(Gauges, local_addr=("127.0.0.1", 0))
        self._spawn_task(self._keep_running())
        self._spawn_task(self._rest_when_alone())

    def _spawn_task(self, work: Awaitable) -> None:
        task = asyncio.ensure_future(work)
        self.background.add(task)
        task.add_done_callback(self.background.discard)

    async def _keep_running(self) -> None:
        while not self.closing:
            try:
                await self._run_nursery()
            except Exception:
                log.exception("the lab stopped")
            if self.job:
                self.job.cancel()
            for future in self.waiting.values():
                future.cancel()
            self.waiting, self.workers, self.slices, self.status = {}, {}, [], "starting"
            await asyncio.sleep(1)

    async def _run_nursery(self) -> None:
        env = {**os.environ, "DATABASE_URL": database.service_url(self.url), "DB_POOL_SIZE": str(POOL),
               "PYTHONPATH": os.pathsep.join(p for p in sys.path if p), "PYTHONDONTWRITEBYTECODE": "1",
               # Forty threads would otherwise each keep an allocator arena of their own.
               "MALLOC_ARENA_MAX": "2", "MALLOC_TRIM_THRESHOLD_": "131072"}
        port = self.udp.get_extra_info("sockname")[1]
        self.nursery = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "sharedfate.lab.nursery", str(port), env=env,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
        while line := await self.nursery.stdout.readline():
            event = json.loads(line)
            match event["event"]:
                case "up":
                    self.ports, self.pids = event, event["pids"]
                    self._spawn_task(self._open())
                case "started":
                    self._answer(event["name"], event)
                case "helper":
                    self.pids[event["name"]] = event["pid"]
                    self.restarts += 1
                    self._spawn_task(self._after_helper(event["name"]))
                case "exit":
                    if event["name"] == "seed":
                        self._answer("seed", event)
                    elif event["name"] in self.workers and self.workers[event["name"]].pid == event["pid"]:
                        self._spawn_task(self._replace(event["name"]))
        await self.nursery.wait()

    def _answer(self, key: str, event: dict) -> None:
        future = self.waiting.pop(key, None)
        if future and not future.done():
            future.set_result(event)

    async def _order(self, key: str | None = None, **order) -> dict | None:
        future = asyncio.get_running_loop().create_future() if key else None
        if future:
            self.waiting[key] = future
        self.nursery.stdin.write(json.dumps(order).encode() + b"\n")
        await self.nursery.stdin.drain()
        return await asyncio.wait_for(future, 30) if future else None

    async def _open(self) -> None:
        try:
            if (await self._order("seed", op="seed"))["code"]:
                raise RuntimeError("the database could not be prepared")
            new = [await self._new_worker() for _ in range(PROCESSES)]
            for worker in new:
                if not await self._ready(worker):
                    raise RuntimeError(f"{worker.name} did not get ready")
            self.slices = [Slice(list(AREAS), [w.name for w in new])]
            await self._route()
            await self._pause(False)
            await self._recover()
            self.status = "ready"
        except Exception as error:
            log.exception("the lab did not start")
            self.error = str(error)
            if self.nursery and self.nursery.returncode is None:
                self.nursery.kill()

    async def _new_worker(self, healthy: bool = True) -> Worker:
        self.count += 1
        name = f"w{self.count}"
        event = await self._order(name, op="worker", name=name, healthy=healthy)
        worker = self.workers[name] = Worker(name, event["pid"], event["port"])
        self.most_processes = max(self.most_processes, len(self.workers))
        return worker

    async def _ready(self, worker: Worker, within: float = READY_WITHIN) -> bool:
        end = time.monotonic() + within
        while time.monotonic() < end:
            with contextlib.suppress(OSError, TimeoutError, ConnectionError):
                await ask(worker.port, "GET", "/_ready", timeout=1)
                return True
            await asyncio.sleep(0.1)
        return False

    async def _stop(self, name: str, now: bool = False) -> None:
        worker = self.workers.pop(name, None)
        if worker:
            await self._order(op="stop", pid=worker.pid, now=now)

    async def _route(self) -> None:
        table = {area: [self.workers[n].port for n in part.workers if n in self.workers]
                 for part in self.slices for area in part.areas}
        await ask(self.ports["router"], "POST", "/_table", table)

    async def _drain(self, port: int, within: float = 10) -> None:
        end = time.monotonic() + within
        while time.monotonic() < end:
            if not (await ask(self.ports["router"], "GET", "/_table"))["busy"].get(str(port)):
                return
            await asyncio.sleep(0.05)

    async def _replace(self, name: str) -> None:
        """A process that died is started again in the same slice."""
        self.workers.pop(name, None)
        part = next((s for s in self.slices if name in s.workers), None)
        if part is None:
            return
        self.restarts += 1
        part.workers.remove(name)
        if part.workers:
            await self._route()
        worker = await self._new_worker()
        await self._ready(worker, 15)
        part.workers.append(worker.name)
        await self._route()

    async def _after_helper(self, name: str) -> None:
        await asyncio.sleep(0.3)
        if name == "router" and self.slices:
            await self._route()
        if name == "load":
            await self._pause(self.paused)

    async def close(self) -> None:
        self.closing = True
        if self.job:
            self.job.cancel()
        if self.nursery and self.nursery.returncode is None:
            self.nursery.stdin.close()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self.nursery.wait(), 5)
        for task in list(self.background):
            task.cancel()

    # --- load ---------------------------------------------------------------------------------

    async def _pause(self, paused: bool) -> None:
        await ask(self.ports["load"], "POST", "/pause", {"paused": paused})
        self.paused = paused

    async def _rest_when_alone(self) -> None:
        """Nobody looks, nothing runs: the traffic stops until somebody does. Later the lab is made new, so that
        the next visitor does not start with a cut that somebody else made."""
        while True:
            await asyncio.sleep(1)
            if self.status != "ready" or self.task:
                continue
            if self.left_behind():
                self.reset("The lab")
                continue
            alone = time.monotonic() - self.seen > IDLE_AFTER
            if alone != self.paused:
                with contextlib.suppress(OSError, TimeoutError, ConnectionError):
                    await self._pause(alone)

    def left_behind(self) -> bool:
        used = self.layout == "slices" or any((self.last, self.move, self.costs, self.error))
        return used and time.monotonic() - self.seen > FORGET_AFTER

    async def _stats(self, start: float, end: float) -> dict:
        return await ask(self.ports["load"], "POST", "/stats", {"start": start, "end": end})

    @staticmethod
    def _by_area(routes: dict) -> dict:
        boxes = {area: {"sent": 0, "good": 0, "failed": 0, "waiting": 0, "ms": []} for area in AREAS}
        for route, row in routes.items():
            box = boxes[route.split("/")[1]]
            for key in box:
                box[key] += row[key]
        for box in boxes.values():
            ms = box.pop("ms")
            box |= {"share": share(box), "p50": percentile(ms, 0.5), "p99": percentile(ms, 0.99)}
        return boxes

    async def _recover(self) -> float:
        """Wait until every area answers again. A process that stays stuck is replaced."""
        started = time.monotonic()
        while True:
            now = time.monotonic()
            boxes = self._by_area(await self._stats(now - 2.2, now - 1.0))
            if all(b["sent"] and b["good"] == b["sent"] for b in boxes.values()) and self._whole():
                return round(now - started, 1)
            if now - started > 60:
                raise RuntimeError("the lab did not get healthy")
            if now - started > 12:
                for name, worker in list(self.workers.items()):
                    if not await self._ready(worker, 1.0):
                        await self._order(op="stop", pid=self.workers[name].pid, now=True)
                await asyncio.sleep(3)
            await asyncio.sleep(0.25)

    def _whole(self) -> bool:
        return sum(len(s.workers) for s in self.slices) == PROCESSES == len(self.workers)

    # --- one thing at a time ------------------------------------------------------------------

    def begin(self, what: str, by: str, seconds: float, work: Callable[[], Awaitable[None]]) -> None:
        if self.status != "ready":
            raise Busy("The lab is still starting. Try again in a few seconds.")
        if self.task:
            left = max(1, round(self.task.started + self.task.seconds - time.monotonic()))
            raise Busy(f"{self.task.by} runs “{self.task.what}”, about {left} s to go. You can watch it here.")
        self.task = Task(what, by, time.monotonic(), seconds)
        self.error = ""
        self.job = asyncio.create_task(self._run(work))

    async def _run(self, work: Callable[[], Awaitable[None]]) -> None:
        try:
            if self.paused:
                await self._pause(False)
            await self._recover()
            await work()
        except CutFailed as error:
            self.error = str(error)
        except (RuntimeError, OSError, TimeoutError, ConnectionError) as error:
            log.exception("a run failed")
            self.error = f"This run stopped early: {error or type(error).__name__}."
            self._spawn_task(self._calm_down())
        finally:
            self.live = None
            self.task = None

    async def _calm_down(self) -> None:
        with contextlib.suppress(Exception):
            await self._slow("insurer", 0, 0)

    def step(self, text: str) -> None:
        if self.task:
            self.task.step = text

    async def _slow(self, name: str, seconds: float, delay: float) -> None:
        await ask(self.ports["outside"][name], "POST", "/_slow", {"name": name, "seconds": seconds, "delay": delay})

    # --- breaking -----------------------------------------------------------------------------

    async def _break(self, area: str, seconds: float, limited: bool = False) -> dict:
        started = time.monotonic()
        lines: list[dict] = []
        if area == "appointments":
            def say(text: str) -> None:
                lines.append({"at": round(time.monotonic() - started, 1), "text": text})
            await asyncio.to_thread(database.undo, self.url)
            started = time.monotonic()
            opened = threading.Event()
            say("a long report on the appointments starts")
            reading = asyncio.create_task(asyncio.to_thread(database.report, self.url, seconds, opened))
            await asyncio.to_thread(opened.wait, 5)
            changing = asyncio.create_task(asyncio.to_thread(database.migrate, self.url, limited, say, seconds + 10))
        else:
            name, delay = SLOW[area]
            await self._slow(name, seconds, delay)
        limits: dict[str, float] = {}
        full: dict[tuple, int] = {}
        end = started + seconds
        while (now := time.monotonic()) < end:
            self._watch_limits(limits, full, now - started)
            settled = now - 1.0
            counted = settled > started + LEAD_IN + 0.5
            since = started + LEAD_IN if counted else max(started, settled - 3)
            if settled > started + 0.3:
                routes = await self._stats(since, settled)
                self.live = {"area": area, "layout": self.layout, "counted": counted, "limited": limited,
                             "boxes": self._by_area(routes), "lines": lines}
            await asyncio.sleep(max(0.05, min(0.4, end - time.monotonic())))
        # Requests due in the last second are answered by the end of the break, so they do not count.
        routes = await self._stats(started + LEAD_IN, end - 1.0)
        row = {
            "area": area, "layout": self.layout, "limited": limited, "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "seconds": seconds, "window": [LEAD_IN, seconds - 1], "boxes": self._by_area(routes), "lines": lines,
            "routes": {r: {"sent": x["sent"], "good": x["good"], "share": share(x)} for r, x in routes.items()},
            "limits": [{"what": k, "after": v} for k, v in sorted(limits.items(), key=lambda i: i[1])],
            "slices": [s.areas for s in self.slices],
        }
        if area == "appointments":
            await reading
            row["through"] = await changing
        self.step("Everything answers again?")
        row["recovered_in"] = await self._recover()
        return row

    def _watch_limits(self, limits: dict, full: dict, after: float) -> None:
        """Write down when a limit was reached first. It must stay reached, a short peak is not a limit."""
        for worker in list(self.workers.values()):
            g = worker.gauge
            if not g:
                continue
            for what, reached in (("event loop", g["loop_blocked"] > 1),
                                  ("threads", g["threads"] >= g["threads_max"]),
                                  ("database connections", g["connections"] >= g["connections_max"])):
                key = worker.name, what
                full[key] = full.get(key, 0) + 1 if reached else 0
                if full[key] == 3 and what not in limits:
                    limits[what] = round(max(0.0, after - (g["loop_blocked"] if what == "event loop" else 0.8)), 1)

    def break_area(self, area: str, by: str) -> None:
        async def work():
            self.step("Breaking and measuring")
            self._keep(await self._break(area, SINGLE))
        self.begin(f"Break {AREAS[area].lower()}", by, SINGLE + 3, work)

    def _keep(self, row: dict) -> None:
        self.last = row
        if row["area"] == "appointments":
            self.migrations["with" if row["limited"] else "without"] = row
        if not row["limited"]:
            self.grids[row["layout"]][row["area"]] = row

    def measure_grid(self, by: str) -> None:
        async def work():
            for number, area in enumerate(AREAS, 1):
                self.step(f"{number} of {len(AREAS)}: {AREAS[area]}")
                self._keep(await self._break(area, IN_GRID))
        self.begin("Measure the whole grid", by, len(AREAS) * (IN_GRID + 1.5) + 2, work)

    def run_migration(self, limited: bool, by: str) -> None:
        async def work():
            self.step("The report runs, the migration wants its lock")
            self._keep(await self._break("appointments", SINGLE, limited))
        self.begin("Run the migration" + (" with a time limit" if limited else ""), by, SINGLE + 5, work)

    # --- cutting ------------------------------------------------------------------------------

    async def _moving(self, what: str, change: Callable[[], Awaitable[None]]) -> None:
        """Count every request that was due while the paths moved."""
        self.most_processes = len(self.workers)
        started = time.monotonic()
        failure = ""
        try:
            await change()
        except CutFailed as error:
            failure = str(error)
        end = time.monotonic()
        await asyncio.sleep(1.2)
        boxes = self._by_area(await self._stats(started - 0.5, end))
        self.move = {
            "what": what, "layout": self.layout, "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "seconds": round(end - started, 1), "sent": sum(b["sent"] for b in boxes.values()),
            "failed": sum(b["failed"] + b["waiting"] for b in boxes.values()),
            "late": sum(b["sent"] - b["good"] - b["failed"] - b["waiting"] for b in boxes.values()),
            "most_processes": self.most_processes, "refused": failure}
        if failure:
            raise CutFailed(failure)

    async def _cut(self, wanted: list[dict], healthy: bool = True) -> None:
        """One process at a time: start the new one, wait until it is healthy, move its paths, then drain and
        stop an old one. So there is never more than one process above the fixed number."""
        kept = max(wanted, key=lambda s: len(s["areas"]))
        rest = self.slices[0]
        try:
            for part in wanted:
                if part is kept:
                    continue
                new = Slice(part["areas"], [])
                for _ in range(part["processes"]):
                    self.step(f"Starting a process for {', '.join(AREAS[a] for a in part['areas'])}")
                    worker = await self._new_worker(healthy)
                    if not await self._ready(worker):
                        await self._stop(worker.name, now=True)
                        raise CutFailed("A new process did not get healthy, so nothing was moved. "
                                        "The old layout still serves all paths.")
                    old = rest.workers[0]
                    port = self.workers[old].port
                    new.workers.append(worker.name)
                    rest.workers.remove(old)
                    if new not in self.slices:
                        rest.areas = [a for a in rest.areas if a not in part["areas"]]
                        self.slices.append(new)
                    await self._route()
                    self.step("Draining an old process")
                    await self._drain(port)
                    await self._stop(old)
        except CutFailed:
            await self._go_back()
            raise

    async def _go_back(self) -> None:
        """Every process can serve every path, so going back is one change of the routing table."""
        self.slices = [Slice(list(AREAS), [name for part in self.slices for name in part.workers])]
        await self._route()

    def cut(self, wanted: list[dict], by: str, healthy: bool = True) -> None:
        if self.layout == "slices":
            raise Busy("The service is already cut. Put it back into one service first.")
        areas = sorted(a for s in wanted for a in s["areas"])
        if areas != sorted(AREAS) or sum(s["processes"] for s in wanted) != PROCESSES or len(wanted) < 2:
            raise ValueError("this plan does not fit the lab")

        async def work():
            self.grids["slices"], self.costs = {}, {k: v for k, v in self.costs.items() if k == "one"}
            await self._moving("Cut into slices", lambda: self._cut(wanted, healthy))
            await self._recover()
        self.begin("Cut into slices", by, 8, work)

    def put_back(self, by: str) -> None:
        if self.layout == "one":
            raise Busy("The service is already one service.")

        async def work():
            await self._moving("Put it back into one service", self._go_back)
            await self._recover()
        self.begin("Put it back into one service", by, 4, work)

    # --- what the cut costs -------------------------------------------------------------------

    async def _rush(self, area: str) -> None:
        self.step(f"{RUSH_RATE} more {AREAS[area].lower()} requests a second, {self.layout.replace('one', 'one service')}")
        await self._recover()
        started = time.monotonic()
        await ask(self.ports["load"], "POST", "/rush", {"area": area, "per_second": RUSH_RATE, "seconds": RUSH_SECONDS})
        await asyncio.sleep(RUSH_SECONDS + 1)
        boxes = self._by_area(await self._stats(started + 1, started + RUSH_SECONDS))
        self.costs[self.layout] = {
            "area": area, "at": datetime.now(UTC).isoformat(timespec="seconds"), "boxes": boxes,
            "slices": [s.areas for s in self.slices],
            "processes": next(len(s.workers) for s in self.slices if area in s.areas)}

    def measure_cost(self, area: str, wanted: list[dict], by: str) -> None:
        """The same rush in both layouts, and back to where it started."""
        async def work():
            self.costs = {}
            before = self.layout
            now = [{"areas": list(s.areas), "processes": len(s.workers)} for s in self.slices]
            await self._rush(area)
            other = self._go_back if before == "slices" else lambda: self._cut(wanted)
            await self._moving("Change the layout to compare", other)
            await self._rush(area)
            back = (lambda: self._cut(now)) if before == "slices" else self._go_back
            await self._moving("Change the layout back", back)
            await self._recover()
        self.begin("Measure the rush in both layouts", by, 2 * RUSH_SECONDS + 16, work)

    def reset(self, by: str) -> None:
        async def work():
            if self.layout == "slices":
                await self._go_back()
            await asyncio.to_thread(database.undo, self.url)
            await self._recover()
            self.forget()
        self.begin("Reset sample data", by, 4, work)

    # --- looking ------------------------------------------------------------------------------

    def state(self) -> dict:
        self.seen = now = time.monotonic()
        task = None
        if self.task:
            task = {"what": self.task.what, "by": self.task.by, "step": self.task.step,
                    "running": round(now - self.task.started, 1),
                    "left": max(0, round(self.task.started + self.task.seconds - now))}
        served = {name: part.areas for part in self.slices for name in part.workers}
        return {
            "status": self.status, "error": self.error, "layout": self.layout, "task": task, "paused": self.paused,
            "areas": AREAS, "slices": [{"areas": s.areas, "processes": len(s.workers)} for s in self.slices],
            "workers": [{"name": w.name, "pid": w.pid, "areas": served.get(w.name, []), **w.gauge}
                        for w in self.workers.values()],
            "grids": self.grids, "live": self.live, "last": self.last, "move": self.move,
            "migrations": self.migrations, "costs": self.costs, "restarts": self.restarts,
            "rush_rate": RUSH_RATE,
        }

    async def totals(self) -> dict:
        return await ask(self.ports["load"], "GET", "/total")
