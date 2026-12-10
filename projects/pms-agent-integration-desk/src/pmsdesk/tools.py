"""Runs one PMS write so that it happens exactly once, or says that it did not."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from .pms import PMSError, Vendor

MAX_ATTEMPTS = 3


@dataclass
class Runner:
    vendor: Vendor
    safe: bool = True
    breaker_open: bool = False
    trace: list = field(default_factory=list)

    def log(self, kind: str, text: str) -> None:
        self.trace.append({"kind": kind, "text": text})

    def run(self, name: str, write: Callable[[str | None], None], landed: Callable[[dict], bool]) -> bool:
        if self.breaker_open:
            self.log("skip", f"{name}: not attempted, circuit breaker is open")
            return False
        key = name if self.safe else None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                write(key)
                self.log("ok", f"{name}: accepted on attempt {attempt}")
                return self.verify(name, landed) if self.safe else True
            except PMSError as e:
                self.log("fail", f"{name}: attempt {attempt} failed ({e})")
                if self.safe and e.ambiguous and self.verify(name, landed):
                    self.log("ok", f"{name}: the first write had landed, so it was not sent again")
                    return True
                if attempt < MAX_ATTEMPTS:
                    self.log("wait", f"back off {200 * 2 ** (attempt - 1)} ms")
        self.breaker_open = True
        self.log("fail", f"{name}: gave up, circuit breaker opened")
        return False

    def verify(self, name: str, landed: Callable[[dict], bool]) -> bool:
        try:
            ok = landed(self.vendor.booking())
        except PMSError as e:
            self.log("fail", f"{name}: could not read back ({e})")
            return False
        self.log("check", f"{name}: read back from the PMS, {'confirmed' if ok else 'not there'}")
        return ok
