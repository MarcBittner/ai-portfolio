"""Event stream. NATS JetStream when NATS_URL is set; an in-process stand-in with the same dedup rule otherwise."""
from __future__ import annotations

import asyncio
import json
import os
from collections import OrderedDict, deque

STREAM = "LOGISTICS"
SUBJECTS = "logistics.>"


class Log:
    """What a downstream consumer has actually received, per session."""

    def __init__(self) -> None:
        self.by_session: OrderedDict[str, deque[dict]] = OrderedDict()

    def add(self, subject: str, seq: int, data: dict) -> None:
        session = subject.split(".")[1]
        self.by_session.setdefault(session, deque(maxlen=40)).append({"seq": seq, "subject": subject, "data": data})
        while len(self.by_session) > 300:
            self.by_session.popitem(last=False)

    def events(self, session: str) -> list[dict]:
        return list(self.by_session.get(session, []))


class MemoryBus:
    name = "in-process stream (no NATS server configured)"

    def __init__(self) -> None:
        self.log = Log()
        self.seen: OrderedDict[str, int] = OrderedDict()
        self.seq = 0

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None

    async def publish(self, subject: str, data: dict, msg_id: str) -> dict:
        if msg_id in self.seen:
            return {"seq": self.seen[msg_id], "duplicate": True}
        self.seq += 1
        self.seen[msg_id] = self.seq
        while len(self.seen) > 2000:
            self.seen.popitem(last=False)
        self.log.add(subject, self.seq, data)
        return {"seq": self.seq, "duplicate": False}


class NatsBus:
    name = "NATS JetStream"

    def __init__(self, url: str) -> None:
        self.url = url
        self.log = Log()
        self.delivered = 0
        self.nc = self.js = None

    async def start(self) -> None:
        import nats
        from nats.js.api import StorageType, StreamConfig

        for attempt in range(50):
            try:
                self.nc = await nats.connect(self.url, connect_timeout=1)
                self.js = self.nc.jetstream()
                await self.js.add_stream(StreamConfig(name=STREAM, subjects=[SUBJECTS], storage=StorageType.MEMORY,
                                                      max_msgs=2000, max_bytes=4_000_000, duplicate_window=600))
                break
            except Exception:
                if attempt == 49:
                    raise
                await asyncio.sleep(0.2)
        await self.js.subscribe(SUBJECTS, cb=self._consume, ordered_consumer=True)

    async def _consume(self, msg) -> None:
        seq = msg.metadata.sequence.stream
        self.log.add(msg.subject, seq, json.loads(msg.data))
        self.delivered = max(self.delivered, seq)

    async def stop(self) -> None:
        if self.nc:
            await self.nc.close()

    async def publish(self, subject: str, data: dict, msg_id: str) -> dict:
        ack = await self.js.publish(subject, json.dumps(data).encode(), headers={"Nats-Msg-Id": msg_id}, timeout=3)
        for _ in range(100):
            if self.delivered >= ack.seq:
                break
            await asyncio.sleep(0.01)
        return {"seq": ack.seq, "duplicate": bool(ack.duplicate)}


def make_bus() -> MemoryBus | NatsBus:
    url = os.environ.get("NATS_URL")
    return NatsBus(url) if url else MemoryBus()
