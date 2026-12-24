"""Steady traffic from a schedule.

Every request has a time at which it is due. It is sent then, whatever happened to the ones before, and its
time counts from then. So a service that stops answering cannot slow down the questions and hide the wait.
"""

import asyncio
import json
import random
import socket
import time
from collections import deque
from datetime import datetime, timedelta

from ..sample.clinic_token import token
from ..sample.source import sample_traffic
from .wire import Target, request, response, serve

CYCLE = 10
IN_TIME = 1.0
GIVE_UP = 30.0
KEEP = 150


def schedule(rates: dict[str, float], rng: random.Random, random_gaps: bool = False) -> list[tuple[float, str]]:
    """One cycle of (offset, route), with exact shares in a shuffled order. Evenly spaced for the steady traffic,
    at random moments for a rush, because people do not arrive in step."""
    names = [name for name, rate in rates.items() for _ in range(round(rate / 60 * CYCLE))]
    rng.shuffle(names)
    if random_gaps:
        return list(zip(sorted(rng.uniform(0, CYCLE) for _ in names), names, strict=True))
    return [(n * CYCLE / len(names), name) for n, name in enumerate(names)]


class Load:
    def __init__(self, router: int):
        self.router = Target(router)
        self.rates = sample_traffic()
        self.rng = random.Random(7)
        self.sent: deque = deque()  # [due, route, seconds or None, status]
        self.total: dict[str, list[int]] = {name: [0, 0, 0] for name in self.rates}
        self.paused = True
        self.rush: tuple[str, float, float] | None = None
        self.lag = 0.0
        self.tasks: set = set()
        self.wake = asyncio.Event()

    def message(self, route: str) -> bytes:
        method, path = route.split(" ")
        r = self.rng
        body = b""
        for part in ("account", "therapist", "appointment", "note", "claim", "payout"):
            path = path.replace(f"{{{part}_id}}", str(r.randint(1, 60 if part == "therapist" else 400)))
        if route == "POST /signin/code":
            path += f"?account_id={r.randint(1, 400)}"
        elif route == "GET /therapists":
            path += f"?city={r.randint(0, 11)}"
        elif route == "GET /appointments/day":
            path += f"?date=2030-01-0{r.randint(1, 9)}"
        elif route == "POST /appointments":
            slot = datetime(2031, 1, 1, 9) + timedelta(hours=r.randint(0, 100))
            body = json.dumps({"therapist_id": r.randint(1, 60), "starts_at": slot.isoformat()}).encode()
        return request(method, path, body, f"authorization: Bearer {token(r.randint(1, 400))}\r\n")

    async def one(self, record: list, message: bytes) -> None:
        try:
            status, _, _ = await asyncio.wait_for(self.router.send(message), GIVE_UP)
        except (ConnectionError, OSError, TimeoutError):
            status = 0
        record[2], record[3] = time.monotonic() - record[0], status
        counts = self.total[record[1]]
        if status // 100 == 2:
            counts[1] += record[2] <= IN_TIME
        else:
            counts[2] += 1

    def fire(self, due: float, route: str) -> None:
        self.lag = max(self.lag * 0.99, time.monotonic() - due)
        record = [due, route, None, None]
        self.sent.append(record)
        self.total[route][0] += 1
        task = asyncio.create_task(self.one(record, self.message(route)))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        while self.sent and self.sent[0][0] < due - KEEP:
            self.sent.popleft()

    async def run(self, rates_of, active, random_gaps: bool = False) -> None:
        while True:
            while not active():
                self.wake.clear()
                await self.wake.wait()
            start = time.monotonic()
            for offset, route in schedule(rates_of(), self.rng, random_gaps):
                due = start + offset
                await asyncio.sleep(max(0, due - time.monotonic()))
                if not active():
                    break
                self.fire(due, route)
            else:
                await asyncio.sleep(max(0, start + CYCLE - time.monotonic()))

    def rush_rates(self) -> dict[str, float]:
        area, per_second, _ = self.rush
        own = {r: rate for r, rate in self.rates.items() if r.split("/")[1].split("/")[0] == area}
        return {r: rate / sum(own.values()) * per_second * 60 for r, rate in own.items()}

    def stats(self, start: float, end: float) -> dict:
        """What became of the requests that were due in this window. Unanswered for a second counts as late."""
        now = time.monotonic()
        rows: dict[str, dict] = {}
        for due, route, seconds, status in self.sent:
            if not start <= due < end:
                continue
            row = rows.setdefault(route, {"sent": 0, "good": 0, "failed": 0, "waiting": 0, "ms": []})
            row["sent"] += 1
            if seconds is None:
                row["waiting"] += 1
            elif status // 100 != 2:
                row["failed"] += 1
            else:
                row["good"] += seconds <= IN_TIME
            row["ms"].append(round((now - due if seconds is None else seconds) * 1000, 1))
        return rows

    async def handle(self, method: str, path: str, message: bytes, body: bytes) -> bytes:
        order = json.loads(body) if body else {}
        answer: object = {}
        if path == "/stats":
            answer = self.stats(order["start"], order["end"])
        elif path == "/pause":
            self.paused = order["paused"]
            self.wake.set()
        elif path == "/rush":
            self.rush = order["area"], order["per_second"], time.monotonic() + order["seconds"]
            self.wake.set()
        elif path == "/total":
            answer = {"routes": self.total, "lag": round(self.lag, 4), "waiting": len(self.tasks)}
        else:
            return response(404, b"{}")
        return response(200, json.dumps(answer).encode())


async def main(sock: socket.socket, router: int) -> None:
    load = Load(router)
    await serve(sock, load.handle)
    await asyncio.gather(
        load.run(lambda: load.rates, lambda: not load.paused),
        load.run(load.rush_rates, lambda: load.rush is not None and time.monotonic() < load.rush[2],
                 random_gaps=True))
