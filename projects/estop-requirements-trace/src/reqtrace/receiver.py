"""Simulated machine-side e-stop receiver: heartbeat watchdog, latched stop, authenticated and sequenced frames."""

import hashlib
import hmac
from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Config:
    heartbeat_ms: int = 100
    missed_limit: int = 4
    processing_ms: int = 30
    reset_needs_release: bool = True
    low_battery_pct: int = 15
    verify_mac: bool = True

    @property
    def timeout_ms(self) -> int:
        return self.heartbeat_ms * self.missed_limit

    @property
    def worst_stop_ms(self) -> int:
        return self.timeout_ms + self.processing_ms

    def value(self, name: str) -> object:
        return getattr(self, name)


PARAMETERS = tuple(f.name for f in fields(Config))

KEY = b"demo-pairing-key"


def sign(kind: str, seq: int, key: bytes = KEY) -> str:
    return hmac.new(key, f"{kind}:{seq}".encode(), hashlib.sha256).hexdigest()


class Receiver:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.now = 0
        self.last_rx = 0
        self.last_seq = 0
        self.stopped = True
        self.reason = "power_on"
        self.pressed = False
        self.warnings: list[str] = []
        self.log: list[tuple[int, str]] = []

    def _stop(self, reason: str) -> None:
        if not self.stopped:
            self.log.append((self.now, reason))
        self.stopped, self.reason = True, reason

    def tick(self, ms: int) -> None:
        for _ in range(ms):
            self.now += 1
            if not self.stopped and self.now - self.last_rx >= self.cfg.timeout_ms:
                self._stop("link_lost")

    def receive(self, kind: str, seq: int, mac: str, battery: int = 100) -> bool:
        if self.cfg.verify_mac and not hmac.compare_digest(mac, sign(kind, seq)):
            self.log.append((self.now, "rejected_bad_mac"))
            return False
        if seq <= self.last_seq:
            self.log.append((self.now, "rejected_replay"))
            return False
        self.last_seq, self.last_rx = seq, self.now
        if battery <= self.cfg.low_battery_pct and "low_battery" not in self.warnings:
            self.warnings.append("low_battery")
        if kind == "stop":
            self.pressed = True
            self._stop("operator_stop")
        elif kind == "release":
            self.pressed = False
        elif kind == "reset" and not (self.pressed and self.cfg.reset_needs_release):
            self.stopped, self.reason = False, "running"
        return True

    def send(self, kind: str, battery: int = 100) -> bool:
        seq = self.last_seq + 1
        return self.receive(kind, seq, sign(kind, seq), battery)
