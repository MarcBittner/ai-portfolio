"""Service level objectives, error budget, burn-rate alerts and structured logs over a rolling window of requests."""
from __future__ import annotations

import json
import math
import threading
from collections import deque

AVAILABILITY_TARGET = 0.99
LATENCY_P95_MS = 500
WINDOW = 400
FAST = 20
FAST_BURN = 14.4
SLOW_BURN = 3.0


def pctl(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, math.ceil(q * len(s)) - 1)]


class Slo:
    def __init__(self):
        self.lock = threading.Lock()
        self.window: deque = deque(maxlen=WINDOW)
        self.logs: deque = deque(maxlen=120)
        self.alerts: deque = deque(maxlen=20)
        self.seq = 0
        self.active: set[str] = set()

    def record(self, op: str, ok: bool, degraded: list[str], latency_ms: float, trace: str):
        good = ok and latency_ms <= LATENCY_P95_MS
        with self.lock:
            self.seq += 1
            self.window.append({"op": op, "ok": ok, "good": good, "degraded": bool(degraded), "ms": latency_ms})
            self.logs.append(json.dumps({"seq": self.seq, "level": "info" if good else ("warn" if ok else "error"), "op": op, "ok": ok, "degraded": degraded, "ms": round(latency_ms), "trace": trace}))
            self._evaluate()

    def _burn(self, rows: list[dict]) -> float:
        if not rows:
            return 0.0
        bad = sum(1 for r in rows if not r["good"])
        return (bad / len(rows)) / (1 - AVAILABILITY_TARGET)

    def _evaluate(self):
        rows = list(self.window)
        fast = self._burn(rows[-FAST:]) if len(rows) >= FAST else 0.0
        slow = self._burn(rows)
        for name, firing, text in (("page: fast burn", fast >= FAST_BURN, f"error budget burning {fast:.1f}x over the last {FAST} requests"), ("ticket: slow burn", slow >= SLOW_BURN and len(rows) >= 50, f"error budget burning {slow:.1f}x over the window")):
            if firing and name not in self.active:
                self.active.add(name)
                self.alerts.append({"seq": self.seq, "alert": name, "detail": text})
                self.logs.append(json.dumps({"seq": self.seq, "level": "alert", "alert": name, "detail": text}))
            elif not firing:
                self.active.discard(name)

    def snapshot(self) -> dict:
        with self.lock:
            rows = list(self.window)
            n = len(rows)
            good = sum(1 for r in rows if r["good"])
            sli = good / n if n else 1.0
            budget = 1 - AVAILABILITY_TARGET
            spent = (1 - sli) / budget if n else 0.0
            lat = [r["ms"] for r in rows if r["ok"]]
            return {"requests": n, "sli": round(sli, 4), "target": AVAILABILITY_TARGET, "latency_p95_ms": round(pctl(lat, 0.95)), "latency_target_ms": LATENCY_P95_MS, "budget_spent": round(min(spent, 9.99), 2), "degraded": sum(1 for r in rows if r["degraded"]), "failed": sum(1 for r in rows if not r["ok"]), "firing": sorted(self.active), "alerts": list(self.alerts)[-6:], "logs": list(self.logs)[-25:]}

    def reset(self):
        with self.lock:
            self.window.clear()
            self.logs.clear()
            self.alerts.clear()
            self.active.clear()
