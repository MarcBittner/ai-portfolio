"""Percentage rollout with stable per-user buckets, a kill switch, a latency guardrail and an audit trail."""
import hashlib
import math
import threading
import time
from dataclasses import dataclass, field

FLAG = "assistant"


def bucket(user_id: str, flag: str = FLAG) -> int:
    return int.from_bytes(hashlib.sha256(f"{flag}:{user_id}".encode()).digest()[:4], "big") % 100


def p95(values: list[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return s[max(0, math.ceil(0.95 * len(s)) - 1)]


@dataclass
class Flag:
    name: str = FLAG
    percent: int = 10
    killed: bool = False
    halted: bool = False
    halt_reason: str = ""
    budget_ms: int = 1500
    min_samples: int = 5
    samples: list[float] = field(default_factory=list)


class Store:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.flag = Flag()
            self.audit: list[dict] = []
            self.inject_ms = 0
            self._log("system", "created", "assistant at 10%")

    def _log(self, actor: str, action: str, detail: str) -> None:
        self.audit.append({"at": time.strftime("%H:%M:%S", time.gmtime()), "actor": actor, "action": action, "detail": detail})
        del self.audit[:-200]

    def evaluate(self, user_id: str) -> dict:
        f, b = self.flag, bucket(user_id)
        if f.killed:
            return {"enabled": False, "bucket": b, "reason": "kill switch is on"}
        if f.halted:
            return {"enabled": False, "bucket": b, "reason": f"halted by guardrail: {f.halt_reason}"}
        if b < f.percent:
            return {"enabled": True, "bucket": b, "reason": f"bucket {b} is under the {f.percent}% rollout"}
        return {"enabled": False, "bucket": b, "reason": f"bucket {b} is outside the {f.percent}% rollout"}

    def set_percent(self, percent: int, actor: str) -> Flag:
        if not 0 <= percent <= 100:
            raise ValueError("percent must be 0-100")
        with self.lock:
            old = self.flag.percent
            self.flag.percent = percent
            self._log(actor, "rollout", f"{old}% -> {percent}%")
            return self.flag

    def kill(self, on: bool, actor: str) -> Flag:
        with self.lock:
            self.flag.killed = on
            if not on:
                self.flag.halted, self.flag.halt_reason, self.flag.samples = False, "", []
            self._log(actor, "kill switch", "on" if on else "off, guardrail reset")
            return self.flag

    def set_inject(self, ms: int, actor: str) -> int:
        if not 0 <= ms <= 5000:
            raise ValueError("inject must be 0-5000 ms")
        with self.lock:
            self.inject_ms = ms
            self._log(actor, "simulated model delay", f"{ms} ms added to each answer's measured latency")
            return ms

    def record_latency(self, ms: float) -> None:
        with self.lock:
            f = self.flag
            f.samples = (f.samples + [ms])[-20:]
            if f.halted or len(f.samples) < f.min_samples:
                return
            cur = p95(f.samples)
            if cur > f.budget_ms:
                f.halted, f.halt_reason = True, f"p95 {cur:.0f} ms over the {f.budget_ms} ms budget"
                self._log("guardrail", "auto-halt", f.halt_reason)

    def snapshot(self) -> dict:
        f = self.flag
        return {"name": f.name, "percent": f.percent, "killed": f.killed, "halted": f.halted, "haltReason": f.halt_reason,
                "budgetMs": f.budget_ms, "p95Ms": round(p95(f.samples), 1), "samples": len(f.samples), "injectMs": self.inject_ms}


store = Store()
