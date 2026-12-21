"""Idempotent payout submission with bounded retries and a dead-letter list."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field


class GatewayDown(Exception):
    pass


class FlakyGateway:
    """Fails the first `fail_first` calls per payout reference, then succeeds."""

    def __init__(self) -> None:
        self.calls: dict[str, int] = {}
        self.sent: list[str] = []

    def send(self, ref: str, cents: int, fail_first: int) -> None:
        self.calls[ref] = self.calls.get(ref, 0) + 1
        if self.calls[ref] <= fail_first:
            raise GatewayDown(f"timeout on attempt {self.calls[ref]}")
        self.sent.append(ref)


@dataclass
class Outcome:
    key: str
    status: str
    attempts: int
    replayed: bool
    log: list[str] = field(default_factory=list)


class PayoutService:
    def __init__(self, gateway: FlakyGateway, sleep: Callable[[float], None], max_attempts: int = 4) -> None:
        self.gateway = gateway
        self.sleep = sleep
        self.max_attempts = max_attempts
        self.ledger: dict[str, Outcome] = {}
        self.dead_letter: list[str] = []
        self.lock = threading.Lock()

    def submit(self, key: str, cents: int, fail_first: int = 0) -> Outcome:
        with self.lock:
            done = self.ledger.get(key)
            if done:
                return Outcome(done.key, done.status, done.attempts, True, ["replayed stored result, gateway not called"])
            log: list[str] = []
            for attempt in range(1, self.max_attempts + 1):
                try:
                    self.gateway.send(key, cents, fail_first)
                except GatewayDown as e:
                    delay = 0.1 * 2 ** (attempt - 1)
                    log.append(f"attempt {attempt}: {e}; retry in {delay:.1f}s")
                    self.sleep(delay)
                    continue
                log.append(f"attempt {attempt}: accepted")
                self.ledger[key] = Outcome(key, "paid", attempt, False, log)
                return self.ledger[key]
            self.dead_letter.append(key)
            log.append(f"gave up after {self.max_attempts} attempts; moved to dead-letter list")
            return Outcome(key, "dead-letter", self.max_attempts, False, log)
