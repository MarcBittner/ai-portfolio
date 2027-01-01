"""One real move: start both sides and the switch, keep readers' requests coming, shift the share, go back."""

import asyncio
import itertools
import time

import aiohttp
from aiohttp import web

from .estate import SYSTEMS
from .plan import group_of, names
from .side import SAMPLE_READERS, Side
from .switch import Switch

ERRORS_BEFORE_GOING_BACK = 3
AT_ONCE = 8
PHASES = [("5", 5, "5% of requests to the new side"), ("25", 25, "25% to the new side"),
          ("100", 100, "All requests to the new side"), ("after", 100, "Old copy no longer updated")]


class Move:
    def __init__(self, moved: set[str], systems: list[str], per_system: int = 20, phase_seconds: float = 2.0):
        self.moved, self.systems = moved, systems
        self.per_system, self.phase_seconds = per_system, phase_seconds
        self.tables = sorted({t for s in systems for t in SYSTEMS[s].writes})
        self.counts = {"old": 0, "new": 0, "errors": 0, "paywall": 0, "subscribed": 0}
        self.phases: list[dict] = []
        self.failed_at: list[float] = []
        self.subscribers: list[str] = []
        self.numbers = itertools.count(1)
        self.outcome = "running"
        self.lost: list[str] | None = None
        self.broken = False
        self.going_back = False
        self.on_phase = lambda phase: None
        self._runners: list[web.AppRunner] = []

    async def __aenter__(self):
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5))
        try:
            await self._start()
        except BaseException:
            # A move stopped while starting never reaches __aexit__.
            await self.__aexit__()
            raise
        return self

    async def _start(self):
        self.sides = {name: Side(name, self.session) for name in ("old", "new")}
        urls = {name: await self._listen(side.app()) for name, side in self.sides.items()}
        self.switch = Switch(self.session, urls, self.moved)
        self.front = await self._listen(self.switch.app())
        for name, side in self.sides.items():
            side.other, side.switch = urls["new" if name == "old" else "old"], self.front
        self.urls = urls

    async def __aexit__(self, *exc):
        for runner in reversed(self._runners):
            await runner.cleanup()
        await self.session.close()

    async def _listen(self, app: web.Application) -> str:
        runner = web.AppRunner(app, access_log=None, shutdown_timeout=0.5)
        await runner.setup()
        self._runners.append(runner)
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        return f"http://127.0.0.1:{runner.addresses[0][1]}"

    def break_new(self) -> None:
        self.broken = True
        self.sides["new"].broken = set(self.systems)

    async def _copy(self, source: str, target: str, changed: bool = False, keep: bool = False) -> None:
        for table in self.tables:
            async with self.session.get(
                f"{self.urls[source]}/rows/{table}", params={"changed": "1"} if changed else {}
            ) as answer:
                rows = await answer.json()
            async with self.session.post(
                f"{self.urls[target]}/sync/{table}", params={"keep": "1"} if keep else {}, json=rows
            ) as answer:
                answer.raise_for_status()

    def _sync(self, on: bool) -> None:
        for side in self.sides.values():
            side.synced = set(self.tables) if on else set()
            if on:
                continue
            side.unsynced = {}

    async def _request(self, system: str, phase: dict) -> None:
        reader = ""
        if system == "subscriptions":
            reader = f"new{next(self.numbers)}@example.org"
        elif system == "signin":
            reader = self.subscribers[-1] if self.subscribers else SAMPLE_READERS[next(self.numbers) % 20]
        method = "POST" if system == "subscriptions" else "GET"
        try:
            async with self.session.request(
                method, f"{self.front}/{system}", params={"reader": reader} if reader else {}
            ) as answer:
                status, side = answer.status, answer.headers.get("X-Side", "old")
        except (TimeoutError, aiohttp.ClientError):
            status, side = 503, "old"
        phase["sent"] += 1
        self.counts[side] += 1
        if system in self.systems:
            phase["moving_" + side] += 1
        if status >= 500 or status == 402:
            self.counts["errors"] += 1
            self.counts["paywall"] += status == 402
            phase["errors"] += 1
            self.failed_at.append(time.monotonic())
        elif system == "subscriptions":
            self.subscribers.append(reader)
            self.counts["subscribed"] += 1

    def _must_go_back(self) -> bool:
        return not self.going_back and self.counts["errors"] >= ERRORS_BEFORE_GOING_BACK

    async def _load(self, label: str, share: int, stop_on_errors: bool) -> None:
        """The same number of requests to every system, every phase, whatever is being moved."""
        phase = {"label": label, "share": share, "sent": 0, "errors": 0, "moving_old": 0, "moving_new": 0}
        self.phases.append(phase)
        queue = [s for _ in range(self.per_system) for s in SYSTEMS]
        gap = self.phase_seconds / len(queue)
        slots = asyncio.Semaphore(AT_ONCE)
        tasks = []

        async def one(system):
            try:
                await self._request(system, phase)
            finally:
                slots.release()

        for system in queue:
            if stop_on_errors and self._must_go_back():
                break
            await slots.acquire()
            tasks.append(asyncio.create_task(one(system)))
            await asyncio.sleep(gap)
        await asyncio.gather(*tasks)

    async def run(self) -> None:
        self.phases.append({"label": "Copying data to the new side", "share": 0, "sent": 0, "errors": 0,
                            "moving_old": 0, "moving_new": 0})
        self._sync(True)
        await self._copy("old", "new", keep=True)
        for key, share, label in PHASES:
            if key == "after":
                await self.switch.hold(self.systems)
                self._sync(False)
                self.switch.release(self.systems)
            else:
                for system in self.systems:
                    self.switch.set_share(system, share)
            self.on_phase(key)
            await self._load(label, share, stop_on_errors=True)
            if self._must_go_back():
                break
        if self.counts["errors"]:
            await self._go_back()
        else:
            self.outcome = "moved"

    async def _go_back(self) -> None:
        """Hold the moving systems, bring over what only the new side has, then point traffic at the old side."""
        self.going_back = True
        await self.switch.hold(self.systems)
        await self._copy("new", "old", changed=True)
        self._sync(True)
        for system in self.systems:
            self.switch.set_share(system, 0)
        self.switch.release(self.systems)
        await self._load("Back on the old side", 0, stop_on_errors=False)
        self.outcome = "went back"

    async def lost_subscribers(self) -> list[str]:
        """Ask the side that answers sign-in now for every reader who subscribed during the move."""
        lost = []
        for reader in self.subscribers:
            async with self.session.get(f"{self.front}/signin", params={"reader": reader}) as answer:
                if answer.status != 200:
                    lost.append(reader)
        return lost

    def snapshot(self) -> dict:
        span = self.failed_at[-1] - self.failed_at[0] if self.failed_at else 0
        return {
            **self.counts,
            "lost": None if self.lost is None else len(self.lost),
            "outcome": self.outcome,
            "systems": self.systems,
            "name": names(self.systems),
            "together": len(self.systems) == len(group_of(self.systems[0])),
            "phase": self.phases[-1]["label"] if self.phases else "Starting",
            "phases": self.phases,
            "broken": self.broken,
            "error_ms": round(span * 1000),
            "calls_across": self.switch.calls_across if hasattr(self, "switch") else 0,
            "last_phase_errors": self.phases[-1]["errors"] if self.phases else 0,
        }
