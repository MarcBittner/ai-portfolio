"""Edge device: signs and hash-chains each reading, queues while the link is down."""
from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass, field

GENESIS = "0" * 64
DEMO_MASTER = b"synthetic-demo-master-key"


def device_key(device: str) -> bytes:
    return hmac.new(DEMO_MASTER, device.encode(), hashlib.sha256).digest()


def rec_hash(rec: dict) -> str:
    body = {k: rec[k] for k in ("device", "seq", "ts", "v", "prev")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def sign(key: bytes, digest: str) -> str:
    return hmac.new(key, digest.encode(), hashlib.sha256).hexdigest()


@dataclass
class Edge:
    device: str
    seq: int = 0
    prev: str = GENESIS
    outbox: list[dict] = field(default_factory=list)
    peak_queue: int = 0

    def capture(self, reading: dict) -> dict:
        rec = {"device": self.device, "seq": self.seq, "ts": reading["ts"],
               "v": {k: reading[k] for k in ("hr", "sbp", "spo2", "rr", "temp")}, "prev": self.prev}
        digest = rec_hash(rec)
        rec["sig"] = sign(device_key(self.device), digest)
        self.seq += 1
        self.prev = digest
        self.outbox.append(rec)
        self.peak_queue = max(self.peak_queue, len(self.outbox))
        return rec

    def flush(self) -> list[dict]:
        batch, self.outbox = self.outbox, []
        return batch


def run_link(device: str, readings: list[dict], outage: tuple[int, int] | None) -> tuple[Edge, list[tuple[int, list[dict]]]]:
    """Capture every reading; deliver to the hub immediately unless the link is down at that moment."""
    edge = Edge(device)
    deliveries: list[tuple[int, list[dict]]] = []
    for r in readings:
        edge.capture(r)
        down = outage is not None and outage[0] <= r["ts"] < outage[1]
        if not down:
            deliveries.append((r["ts"], edge.flush()))
    if edge.outbox:
        deliveries.append((readings[-1]["ts"], edge.flush()))
    return edge, deliveries
