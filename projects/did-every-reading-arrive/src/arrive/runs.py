"""One visitor's run: drive the truck program tick by tick and count what the store holds."""

import json
import os
import subprocess
import sys
import threading
import uuid
from collections import OrderedDict
from pathlib import Path

import psycopg

from arrive import store
from arrive.clock import CUT_TRUCK, STEP, TRUCKS, time_of
from arrive.link import Link

WARM_TICKS = 60
MEMORY = {"large": 720, "small": 60}
KEEP_RUNS = 20
FRAMES = 20
SETTLE_TICKS = 6


class Gone(Exception):
    pass


class Done(Exception):
    pass


class Fleet:
    """The truck program, started again if it has stopped. Its runs do not survive that."""

    def __init__(self, port: int):
        self.port = port
        self.process: subprocess.Popen | None = None

    def ask(self, **command) -> dict:
        if self.process is None or self.process.poll() is not None:
            env = {**os.environ, "PYTHONPATH": str(Path(__file__).parents[1])}
            self.process = subprocess.Popen(
                [sys.executable, "-m", "arrive.truck", str(self.port)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env,
            )
        self.process.stdin.write(json.dumps(command) + "\n")
        self.process.stdin.flush()
        return json.loads(self.process.stdout.readline())

    def kill(self) -> None:
        if self.process:
            self.process.kill()
            self.process.wait()


class Runs:
    def __init__(self, dsn: str):
        self.writer = psycopg.connect(dsn, autocommit=True)
        self.reader = psycopg.connect(dsn, autocommit=True)
        store.reset_schema(self.writer)
        self.receiver = store.Receiver(self.writer)
        self.link = Link(self.receiver)
        self.fleet = Fleet(self.link.port)
        self.runs: OrderedDict[str, dict] = OrderedDict()
        self.lock = threading.Lock()

    def close(self) -> None:
        self.fleet.kill()
        self.link.shutdown()
        self.link.server_close()
        self.writer.close()
        self.reader.close()

    def frame(self, run: str, state: dict, link_up: bool) -> dict:
        once = self.runs[run]["once"]
        found = store.counts(self.reader, run, once)
        trucks = []
        for n in TRUCKS:
            made = state["made"][str(n)]
            c = found.get(n, store.Count(0, 0, 0))
            trucks.append({"truck": n, "made": made, "stored": c.stored, "missing": made - c.stored,
                           "twice": c.twice, "age_s": (made - c.newest) * STEP})
        cut = next(t for t in trucks if t["truck"] == CUT_TRUCK)
        lost = store.not_stored(self.reader, run, CUT_TRUCK, state["pushed_out"], once)
        return {"clock": time_of(cut["made"]), "link_up": link_up, "trucks": trucks,
                "waiting": cut["missing"] - lost, "lost": lost}

    def tick(self, run: str, link_up: bool) -> dict:
        state = self.fleet.ask(do="tick", run=run, link=link_up)
        if not state["known"]:
            raise Gone
        return state

    def cut(self, minutes: int, once: bool, memory: str) -> dict:
        with self.lock:
            while len(self.runs) >= KEEP_RUNS:
                self.drop(next(iter(self.runs)))
            run = uuid.uuid4().hex
            self.runs[run] = {"once": once, "restored": False}
            self.receiver.open(run, once)
            self.fleet.ask(do="new", run=run, memory=MEMORY[memory])
            for _ in range(WARM_TICKS):
                state = self.tick(run, True)
            frames = [self.frame(run, state, False)]
            ticks = minutes * 60 // STEP
            for i in range(1, ticks + 1):
                state = self.tick(run, False)
                if i % max(1, ticks // FRAMES) == 0 or i == ticks:
                    frames.append(self.frame(run, state, False))
            return {"run": run, "frames": frames}

    def restore(self, run: str) -> dict:
        with self.lock:
            if run not in self.runs:
                raise Gone
            if self.runs[run]["restored"]:
                raise Done
            frames: list[dict] = []
            ticks = every = 0
            state: dict = {}
            while not ticks or state["waiting"]:
                try:
                    state = self.tick(run, True)
                except Gone:
                    self.drop(run)
                    raise
                ticks += 1
                every = every or max(1, state["waiting"] // 9 // FRAMES)
                if ticks == 1 or ticks % every == 0 or not state["waiting"]:
                    frames.append(self.frame(run, state, True))
            for _ in range(SETTLE_TICKS):
                state = self.tick(run, True)
            last = self.frame(run, state, True)
            self.runs[run]["restored"] = True
            return {"frames": frames + [last], "result": self.result(run, state, last, ticks * STEP)}

    def result(self, run: str, state: dict, last: dict, caught_up_s: int) -> dict:
        once = self.runs[run]["once"]
        gaps = [
            {"truck": t["truck"], "from": a, "to": b, "from_time": time_of(a), "to_time": time_of(b)}
            for t in last["trucks"] if t["missing"]
            for a, b in store.missing_ranges(self.reader, run, t["truck"], state["made"][str(t["truck"])], once)
        ]
        stats = self.receiver.stats(run)
        return {
            "complete": not gaps, "gaps": gaps, "once": once, "caught_up_s": caught_up_s,
            "made": sum(t["made"] for t in last["trucks"]), "stored": sum(t["stored"] for t in last["trucks"]),
            "missing": sum(t["missing"] for t in last["trucks"]), "twice": sum(t["twice"] for t in last["trucks"]),
            "refused": stats.refused, "lost_confirmations": stats.lost_confirmations,
        }

    def drop(self, run: str) -> None:
        with_truck = self.runs.pop(run, None)
        if with_truck is not None:
            self.fleet.ask(do="drop", run=run)
            self.receiver.forget(run)

    def reset(self, run: str) -> None:
        with self.lock:
            self.drop(run)
