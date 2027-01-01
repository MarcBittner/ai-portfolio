"""Runs the agents: side by side where they can be, each with a deadline and one second try."""

import asyncio
import heapq
from dataclasses import dataclass, field
from itertools import count


class VirtualClock:
    """A clock that jumps to the next sleeper, so a silent agent costs no real time."""

    def __init__(self):
        self.now = 0
        self._sleepers = []
        self._order = count()

    async def sleep(self, seconds):
        woken = asyncio.get_running_loop().create_future()
        heapq.heappush(self._sleepers, (self.now + seconds, next(self._order), woken))
        await woken

    async def run(self, work):
        task = asyncio.ensure_future(work)
        while not task.done():
            for _ in range(50):
                await asyncio.sleep(0)
            if task.done() or not self._sleepers:
                continue
            at, _, woken = heapq.heappop(self._sleepers)
            if not woken.done():
                self.now = at
                woken.set_result(None)
        return task.result()


@dataclass
class Run:
    findings: dict = field(default_factory=dict)
    log: list = field(default_factory=list)
    result: object = None


class _Calls:
    """Calls with a deadline and a log. An answer after its deadline is written down and never used."""

    def __init__(self, ask, clock, deadline):
        self.ask, self.clock, self.deadline = ask, clock, deadline
        self.run = Run()
        self.late = []

    def note(self, agent, event, **more):
        self.run.log.append({"at": round(self.clock.now, 1), "agent": agent, "event": event, **more})

    def _arrived_late(self, agent):
        def done(call):
            if not call.cancelled() and not call.exception():
                self.note(agent, "late answer, ignored")
        return done

    async def one(self, agent, given=None):
        for attempt in (1, 2):
            self.note(agent, "asked", attempt=attempt, given=[given.agent] if given else [])
            call = asyncio.ensure_future(self.ask(agent, given, attempt))
            timer = asyncio.ensure_future(self.clock.sleep(self.deadline))
            await asyncio.wait({call, timer}, return_when=asyncio.FIRST_COMPLETED)
            if call.done():
                timer.cancel()
                if call.exception():
                    self.note(agent, "unusable answer", why=str(call.exception())[:200])
                    continue
                self.note(agent, "answered")
                return call.result()
            self.note(agent, "no answer", after_seconds=self.deadline)
            call.add_done_callback(self._arrived_late(agent))
            self.late.append(call)
        self.note(agent, "marked missing")
        return None

    async def finish(self, decide, grace):
        self.run.result = decide(dict(self.run.findings))
        self.note("check", "verdict")
        waiting = [c for c in self.late if not c.done()]
        if waiting:
            timer = asyncio.ensure_future(self.clock.sleep(grace))
            await asyncio.wait([*waiting, timer], return_when=asyncio.FIRST_COMPLETED)
            timer.cancel()
            for call in waiting:
                call.cancel()
        return self.run


async def investigate(ask, decide, clock, deadline=30, grace=120) -> Run:
    """Three agents. `ask(agent, given_finding, attempt)` answers; `decide(findings)` is the check."""
    calls = _Calls(ask, clock, deadline)

    async def one(agent, given=None):
        answer = await calls.one(agent, given)
        if answer:
            calls.run.findings[agent] = answer
        return answer

    async def programs_then_connections():
        await one("connections", await one("programs"))

    await asyncio.gather(one("signins"), programs_then_connections())
    return await calls.finish(decide, grace)


async def investigate_alone(ask, decide, clock, deadline=30, grace=120) -> Run:
    """One agent with all lines; its one answer holds a finding for each of the three questions."""
    calls = _Calls(ask, clock, deadline)
    calls.run.findings = await calls.one("single") or {}
    return await calls.finish(decide, grace)
