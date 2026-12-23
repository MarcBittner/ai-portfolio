"""Order traffic, the reservation rule and the drop run. No cloud code here."""

import math
import random
import time
from dataclasses import asdict, dataclass

SIZES = {"XS": 10, "S": 24, "M": 30, "L": 24, "XL": 14, "1X": 10, "2X": 8}
MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class Order:
    order_id: str
    size: str
    qty: int


@dataclass(frozen=True)
class Settings:
    shoppers: int = 150
    repeat_percent: int = 20
    idempotent: bool = True
    failing_size: str = ""
    seed: int = 7


def traffic(s: Settings) -> list[Order]:
    """Messages as a checkout would publish them: some shoppers' orders are sent twice."""
    rng = random.Random(s.seed)
    sizes, weights = list(SIZES), list(SIZES.values())
    orders = [
        Order(f"A{i:04d}", rng.choices(sizes, weights)[0], 2 if rng.random() < 0.1 else 1)
        for i in range(1, s.shoppers + 1)
    ]
    repeats = rng.sample(orders, round(len(orders) * s.repeat_percent / 100))
    messages = list(orders)
    for o in repeats:
        messages.insert(rng.randint(messages.index(o) + 1, len(messages)), o)
    return messages


def decide(order: Order, already_seen: bool, available: int) -> str:
    if already_seen:
        return "repeat"
    return "reserved" if order.qty <= available else "sold_out"


class Drop:
    """One drop on one backend. The backend stores stock and orders and carries messages."""

    def __init__(self, backend):
        self.backend = backend
        self.settings = Settings()
        self.messages: list[Order] = []
        self.counts = self._zero()
        self.log: list[str] = []
        self.ran = False
        self.seconds = 0.0

    @staticmethod
    def _zero():
        return {"delivered": 0, "reserved": 0, "sold_out": 0, "repeat": 0, "failed": 0, "dead_lettered": 0}

    def run(self, settings: Settings):
        self.settings, self.counts, self.log, self.ran = settings, self._zero(), [], True
        self.messages = traffic(settings)
        self.backend.reset(SIZES)
        started = time.monotonic()
        self.backend.publish(self.messages)
        self._drain(settings.failing_size)
        self.seconds = time.monotonic() - started
        return self.state()

    def replay(self):
        """The fault is fixed: send the dead-lettered orders through the same consumer again."""
        dead = self.backend.take_dead_letters()
        if dead:
            self.log.append(f"Replayed {len(dead)} dead-lettered orders after the fix.")
            self.settings = Settings(**{**asdict(self.settings), "failing_size": ""})
            self.backend.publish(dead)
            self._drain("")
        return self.state()

    def _drain(self, failing_size: str):
        attempts: dict[str, int] = {}

        def handle(order: Order, message_id: str) -> bool:
            self.counts["delivered"] += 1
            if order.size == failing_size:
                attempts[message_id] = attempts.get(message_id, 0) + 1
                self.counts["failed"] += 1
                if attempts[message_id] < MAX_ATTEMPTS:
                    return False
                self.backend.dead_letter(order)
                self.counts["dead_lettered"] += 1
                if self.counts["dead_lettered"] == 1:
                    self.log.append(
                        f"Order {order.order_id} failed {MAX_ATTEMPTS} times (size {order.size}); "
                        "moved to the dead-letter topic."
                    )
                return True
            key = order.order_id if self.settings.idempotent else f"{order.order_id}/{self.counts['delivered']}"
            result = self.backend.reserve(key, order)
            self.counts[result] += 1
            if result == "repeat" and self.counts["repeat"] == 1:
                self.log.append(f"Order {order.order_id} arrived again; already recorded, so no stock taken.")
            return True

        self.backend.consume(handle)

    def state(self):
        available = self.backend.available() if self.ran else dict(SIZES)
        lines = self.backend.reserved_lines() if self.ran else []
        held = {size: 0 for size in SIZES}
        owners: dict[str, int] = {}
        for order_id, size, qty in lines:
            held[size] += qty
            owners[order_id] = owners.get(order_id, 0) + 1
        wasted = sum(qty * (1 - 1 / owners[oid]) for oid, _, qty in lines)
        dead = self.backend.dead_letter_count() if self.ran else 0
        published = {o.order_id for o in self.messages}
        return {
            "ran": self.ran,
            "settings": asdict(self.settings),
            "counts": self.counts,
            "published": len(self.messages),
            "shoppers": len(published),
            "seconds": round(self.seconds, 1),
            "sizes": [
                {"size": s, "stock": SIZES[s], "held": held[s], "left": available[s]} for s in SIZES
            ],
            "units_held_twice": round(wasted),
            "shoppers_held_twice": sum(1 for n in owners.values() if n > 1),
            "books_balance": all(held[s] + available[s] == SIZES[s] for s in SIZES),
            "dead_letters": dead,
            "log": self.log[-8:],
        }


def rows_needed(orders_per_second: int, commit_ms: float) -> dict:
    """Writers to one stock row queue behind each other, so one row tops out at 1000 / commit_ms writes a second."""
    per_row = 1000 / commit_ms
    return {"per_row_limit": math.floor(per_row), "counter_rows": max(1, math.ceil(orders_per_second / (per_row * 0.7)))}
