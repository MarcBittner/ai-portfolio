"""Coalesced, sharded fan-out: a model for the cost, and the hub that drives live WebSockets."""

from __future__ import annotations

import asyncio
import math
import random
from collections import Counter

from fastapi import WebSocket


def simulate(listeners: int, reactions_per_s: float, seconds: int = 60, window_ms: int = 250,
             shard_size: int = 500, seed: int = 3) -> dict:
    rng = random.Random(seed)
    windows = seconds * 1000 // window_ms
    lam = reactions_per_s * window_ms / 1000
    per_window = [_poisson(rng, lam) for _ in range(windows)]
    reactions = sum(per_window)
    active = sum(1 for c in per_window if c)
    shards = math.ceil(listeners / shard_size)
    naive = reactions * listeners
    coalesced_to_listeners = active * listeners
    return {
        "listeners": listeners, "reactions": reactions, "windows": windows, "active_windows": active,
        "shards": shards, "window_ms": window_ms,
        "naive_messages": naive,
        "coalesced_messages": coalesced_to_listeners,
        "api_to_shard_messages": active * shards,
        "reduction": (naive / coalesced_to_listeners) if coalesced_to_listeners else None,
        "peak_per_listener_per_s": 1000 / window_ms,
    }


def _poisson(rng: random.Random, lam: float) -> int:
    if lam > 30:
        return max(0, round(rng.gauss(lam, math.sqrt(lam))))
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


class Hub:
    def __init__(self, window_ms: int = 250):
        self.window = window_ms / 1000
        self.subs: dict[str, set[WebSocket]] = {}
        self.pending: dict[str, Counter] = {}
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.get_running_loop().create_task(self._run())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            self._task = None

    async def join(self, room: str, ws: WebSocket) -> None:
        await ws.accept()
        self.subs.setdefault(room, set()).add(ws)

    def leave(self, room: str, ws: WebSocket) -> None:
        self.subs.get(room, set()).discard(ws)

    def publish(self, room: str, kind: str) -> None:
        if self.subs.get(room):
            self.pending.setdefault(room, Counter())[kind] += 1

    async def flush(self) -> int:
        sent = 0
        for room, counts in list(self.pending.items()):
            del self.pending[room]
            msg = {"type": "tick", "room": room, "counts": dict(counts), "total": sum(counts.values())}
            for ws in list(self.subs.get(room, ())):
                try:
                    await ws.send_json(msg)
                    sent += 1
                except Exception:
                    self.leave(room, ws)
        return sent

    async def _run(self) -> None:
        while True:
            await asyncio.sleep(self.window)
            await self.flush()
