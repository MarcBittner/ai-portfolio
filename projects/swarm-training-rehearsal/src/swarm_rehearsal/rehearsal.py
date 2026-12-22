import asyncio
import random
import statistics
from dataclasses import dataclass, field

import numpy as np

from . import model, vclock
from .net import Link, Meter, TransferFailed, transfer
from .store import ObjectStore, load_latest, save_checkpoint

UPDATE_MB = 60.0
SHARD_MB = 20.0
CHECKPOINT_MB = 240.0
HUB_MBPS = 1000.0
HEARTBEAT_S = 10.0
MISSED_BEATS = 3
HORIZON_S = 24 * 3600.0
BATCH = 96
MAX_RESTARTS = 300
QUORUM_GRACE = 1.6

# (uplink factor, latency factor, loss factor, churn factor, compute seconds per round)
CLASSES = {
    "aws": (6.0, 0.6, 0.2, 0.3, 30.0),
    "gcp": (6.0, 0.7, 0.2, 0.3, 32.0),
    "azure": (5.0, 0.8, 0.2, 0.3, 34.0),
    "consumer": (1.0, 1.0, 1.0, 1.0, 55.0),
}


@dataclass(frozen=True)
class Scenario:
    aws: int = 3
    gcp: int = 3
    azure: int = 2
    consumer: int = 24
    uplink_mbps: float = 25.0
    latency_ms: float = 90.0
    loss_pct: float = 1.0
    churn_per_hour: float = 2.0
    rounds: int = 40
    checkpoint_every: int = 5
    quorum_pct: int = 75
    crash_coordinator: bool = True
    corrupt_newest: bool = False
    seed: int = 7


@dataclass
class Node:
    name: str
    kind: str
    link: Link
    compute_s: float
    outages: list[tuple[float, float]]
    contributed: int = 0
    failures: int = 0
    meter: Meter = field(default_factory=Meter)

    def up_at(self, t: float) -> bool:
        return not any(a <= t < b for a, b in self.outages)

    def next_leave(self, t: float) -> float:
        return next((a for a, _ in self.outages if a > t), HORIZON_S * 2)


def build_fleet(s: Scenario) -> list[Node]:
    """Churn is drawn once from the seed, so both policies face exactly the same departures."""
    nodes = []
    for kind, (bw, lat, loss, churn, compute) in CLASSES.items():
        for i in range(getattr(s, kind)):
            rng = random.Random(f"{s.seed}:{kind}:{i}")
            jitter = rng.uniform(0.6, 1.4) if kind == "consumer" else rng.uniform(0.9, 1.1)
            link = Link(
                up_mbps=round(s.uplink_mbps * bw * jitter, 1),
                down_mbps=round(s.uplink_mbps * bw * jitter * 4, 1),
                latency_ms=round(s.latency_ms * lat / jitter, 1),
                loss=round(s.loss_pct / 100 * loss, 5),
            )
            outages, t = [], 0.0
            rate = s.churn_per_hour * churn / 3600
            while rate > 0 and t < HORIZON_S:
                t += rng.expovariate(rate)
                gone = rng.expovariate(1 / 420)
                outages.append((t, t + gone))
                t += gone
            nodes.append(Node(f"{kind}-{i:02d}", kind, link, compute / jitter, outages))
    return nodes


class Run:
    def __init__(self, s: Scenario, policy: str) -> None:
        self.s, self.policy = s, policy
        self.nodes = build_fleet(s)
        self.x, self.y = model.dataset(s.seed)
        self.params = model.init(s.seed)
        self.opt = model.Adam(self.params)
        self.store = ObjectStore()
        self.events: list[dict] = []
        self.curve: list[tuple[float, float, int]] = []
        self.restarts = self.redone = self.late = 0
        self.wasted_mb = 0.0

    def now(self) -> float:
        return asyncio.get_running_loop().time()

    def log(self, text: str) -> None:
        self.events.append({"t": round(self.now()), "text": text})

    async def work(self, node: Node, step: int, params) -> list[np.ndarray]:
        rng = random.Random(f"{self.s.seed}:{node.name}:{step}:{self.restarts}")
        await transfer(node.link, UPDATE_MB, False, rng, node.meter)
        await transfer(node.link, SHARD_MB, False, rng, node.meter)
        shard = (step * len(self.nodes) + self.nodes.index(node)) % model.SHARDS
        size = len(self.y) // model.SHARDS
        picks = np.random.default_rng([self.s.seed, step, shard]).integers(0, size, BATCH) + shard * size
        await asyncio.sleep(node.compute_s)
        grads = model.gradient(params, self.x[picks], self.y[picks])
        await transfer(node.link, UPDATE_MB, True, rng, node.meter)
        return grads

    async def watched(self, node: Node, step: int, params):
        """Cancel the work when the node leaves; the coordinator only learns after missed heartbeats."""
        leave = node.next_leave(self.now())
        try:
            async with asyncio.timeout_at(leave):
                return await self.work(node, step, params)
        except TimeoutError:
            node.failures += 1
            await asyncio.sleep(HEARTBEAT_S * MISSED_BEATS)
            return f"{node.name} left the swarm"
        except TransferFailed as exc:
            node.failures += 1
            return f"{node.name} {exc}"

    async def one_round(self, step: int):
        alive = [n for n in self.nodes if n.up_at(self.now())]
        if not alive:
            await asyncio.sleep(60)
            return None
        params = [a.copy() for a in self.params]
        tasks = {asyncio.create_task(self.watched(n, step, params)): n for n in alive}
        strict = self.policy == "wait_for_all"
        need = len(alive) if strict else max(1, -(-len(alive) * self.s.quorum_pct // 100))
        start, got, pending, deadline = self.now(), [], set(tasks), None
        while pending:
            timeout = None if deadline is None else max(0.0, deadline - self.now())
            done, pending = await asyncio.wait(pending, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
            if not done:
                break
            for task in sorted(done, key=lambda t: tasks[t].name):
                result = task.result()
                if isinstance(result, str):
                    if strict:
                        if self.restarts < 8:
                            self.log(f"Round {step}: {result}. Round thrown away and restarted.")
                        await self.abandon(pending, tasks)
                        self.restarts += 1
                        self.wasted_mb += len(got) * UPDATE_MB
                        return None
                else:
                    got.append((tasks[task], result))
            if len(got) >= need and deadline is None and not strict:
                deadline = start + (self.now() - start) * QUORUM_GRACE
        await self.abandon(pending, tasks)
        self.late += len(pending)
        self.wasted_mb += len(pending) * UPDATE_MB
        if len(got) < max(1, need // 2):
            self.restarts += 1
            self.log(f"Round {step}: only {len(got)} updates arrived. Restarted.")
            return None
        return got

    async def abandon(self, pending, tasks) -> None:
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)

    async def checkpoint(self, step: int) -> None:
        await asyncio.sleep(CHECKPOINT_MB * 8 / HUB_MBPS)
        save_checkpoint(self.store, step, self.params + self.opt.state())

    async def train(self) -> int:
        step, crashed = 0, False
        crash_at = self.s.rounds * 3 // 5 + max(1, self.s.checkpoint_every - 2)
        await self.checkpoint(0)
        while step < self.s.rounds and self.now() < HORIZON_S and self.restarts < MAX_RESTARTS:
            got = await self.one_round(step + 1)
            if got is None:
                continue
            step += 1
            self.opt.step(self.params, [np.mean([g[i] for _, g in got], axis=0) for i in range(4)])
            for node, _ in got:
                node.contributed += 1
            loss, _ = model.evaluate(self.params, self.x, self.y)
            self.curve.append((round(self.now()), round(loss, 4), step))
            if step % self.s.checkpoint_every == 0:
                await self.checkpoint(step)
            if self.s.crash_coordinator and not crashed and step >= min(crash_at, self.s.rounds - 1):
                crashed = True
                if self.s.corrupt_newest:
                    newest = max(k for k in self.store.objects if k.endswith(".npz"))
                    self.store.objects[newest] = self.store.objects[newest][:-100]
                self.log(f"Round {step}: coordinator crashed and lost its memory.")
                await asyncio.sleep(120)
                restored, saved, rejected = load_latest(self.store)
                for bad in rejected:
                    self.log(f"Checkpoint of round {bad} failed its checksum and was skipped.")
                self.params = saved[:4]
                self.opt.load(saved[4:])
                self.redone += step - restored
                self.log(f"Restored the checkpoint of round {restored}. {step - restored} rounds to redo.")
                step = restored
        if step < self.s.rounds:
            self.log(f"Gave up at round {step} of {self.s.rounds}: {self.restarts} rounds thrown away.")
        return step

    async def execute(self) -> dict:
        done = await self.train()
        end = self.now()
        loss, acc = model.evaluate(self.params, self.x, self.y)
        meters = [n.meter for n in self.nodes]
        return {
            "policy": self.policy,
            "finished": done >= self.s.rounds,
            "rounds_done": done,
            "hours": round(end / 3600, 2),
            "accuracy": round(acc * 100, 1),
            "loss": round(loss, 3),
            "restarts": self.restarts,
            "rounds_redone": self.redone,
            "late_updates": self.late,
            "retries": sum(m.retries for m in meters),
            "wasted_gb": round((self.wasted_mb + sum(m.resent_mb for m in meters)) / 1000, 1),
            "median_round_s": round(statistics.median(
                [b[0] - a[0] for a, b in zip(self.curve, self.curve[1:])] or [end])),
            "curve": self.curve,
            "events": self.events,
            "nodes": [
                {"name": n.name, "kind": n.kind, "up_mbps": n.link.up_mbps,
                 "effective_up_mbps": round(n.link.rate_mbps(True), 1), "latency_ms": n.link.latency_ms,
                 "contributed": n.contributed, "failures": n.failures,
                 "outages": [(round(a), round(min(b, end))) for a, b in n.outages if a < end]}
                for n in self.nodes
            ],
        }


def rehearse(s: Scenario) -> dict:
    return {p: vclock.run(Run(s, p).execute()) for p in ("wait_for_all", "quorum")}
