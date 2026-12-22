import asyncio
import math
import random
from dataclasses import dataclass

MSS_BITS = 1460 * 8
STREAMS = 16
CHUNKS = 4
MAX_TRIES = 5


class TransferFailed(Exception):
    pass


@dataclass(frozen=True)
class Link:
    up_mbps: float
    down_mbps: float
    latency_ms: float
    loss: float

    def rate_mbps(self, up: bool) -> float:
        """Shaped bandwidth, capped by the Mathis TCP throughput bound over parallel streams."""
        cap = self.up_mbps if up else self.down_mbps
        if self.loss <= 0:
            return cap
        rtt = max(2 * self.latency_ms, 1) / 1000
        mathis = STREAMS * MSS_BITS / rtt * 1.22 / math.sqrt(self.loss) / 1e6
        return min(cap, mathis)


@dataclass
class Meter:
    sent_mb: float = 0.0
    resent_mb: float = 0.0
    retries: int = 0


async def transfer(link: Link, size_mb: float, up: bool, rng: random.Random, meter: Meter) -> None:
    """Send in chunks; a reset connection costs only that chunk, retried with backoff and jitter."""
    chunk = size_mb / CHUNKS
    seconds = chunk * 8 / link.rate_mbps(up)
    reset_chance = min(0.6, link.loss * 4)
    for _ in range(CHUNKS):
        for attempt in range(MAX_TRIES):
            await asyncio.sleep(link.latency_ms / 1000 + seconds)
            meter.sent_mb += chunk
            if rng.random() >= reset_chance:
                break
            meter.resent_mb += chunk
            meter.retries += 1
            await asyncio.sleep(min(30, 2**attempt) * (0.5 + rng.random()))
        else:
            raise TransferFailed(f"chunk failed {MAX_TRIES} times")


def tc_commands(link: Link, device: str = "eth0") -> str:
    """Linux traffic-control rules that reproduce this link's egress on a real host."""
    netem = f"delay {link.latency_ms:g}ms {link.latency_ms / 5:g}ms loss {link.loss * 100:g}%"
    return "\n".join([
        f"tc qdisc add dev {device} root handle 1: netem {netem}",
        f"tc qdisc add dev {device} parent 1:1 handle 10: tbf rate {link.up_mbps:g}mbit burst 256kbit latency 400ms",
    ])
