"""Per-visitor state: the running configuration, test results and a hash-chained audit trail."""
from __future__ import annotations

import hashlib
import json

from .plant import Config, Tuning, with_changes
from .qualify import execute, fingerprint, matrix

CHANGES = {
    "aggressive": ("Speed up the pressure loop (higher gain)", {"pressure_loop": Tuning(12.0, 1.2)}),
    "no_interlock": ("Remove the door interlock", {"door_interlock": False}),
    "wide_alarm": ("Widen the pressure alarm limit to 2 Pa", {"pressure_low": 2.0}),
    "softer": ("Soften the pressure loop (lower gain)", {"pressure_loop": Tuning(1.6, 0.16)}),
}


class Refused(Exception):
    pass


class Store:
    def __init__(self) -> None:
        self.approved = Config()
        self.candidate: Config | None = None
        self.change: str | None = None
        self.results: list[dict] = []
        self.audit: list[dict] = []

    @property
    def running(self) -> Config:
        return self.candidate or self.approved

    def log(self, action: str, detail: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 16
        entry = {"n": len(self.audit) + 1, "action": action, "detail": detail, "prev": prev}
        entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:16]
        self.audit.append(entry)
        del self.audit[:-200]

    def qualify(self) -> list[dict]:
        self.results = execute(self.running)
        failed = [r["test"] for r in self.results if r["result"] == "FAIL"]
        self.log("protocols executed", f"config {fingerprint(self.running)}, failed: {', '.join(failed) or 'none'}")
        return self.results

    def propose(self, key: str) -> None:
        title, changes = CHANGES[key]
        self.candidate = with_changes(self.approved, **changes)
        self.change = key
        self.log("change requested", title)

    def release(self) -> None:
        if self.candidate is None:
            raise Refused("No change is open.")
        rows = matrix(self.results, fingerprint(self.candidate))
        bad = [f"{r['test']} {r['status']}" for r in rows if r["status"] != "PASS"]
        if bad:
            self.log("release refused", ", ".join(bad))
            raise Refused(f"Release refused: {', '.join(bad)}.")
        self.log("change released", CHANGES[self.change][0])
        self.approved, self.candidate, self.change = self.candidate, None, None

    def reject(self) -> None:
        if self.candidate is None:
            raise Refused("No change is open.")
        self.log("change rejected", CHANGES[self.change][0])
        self.candidate, self.change, self.results = None, None, []

    def trace(self) -> list[dict]:
        return matrix(self.results, fingerprint(self.running))
