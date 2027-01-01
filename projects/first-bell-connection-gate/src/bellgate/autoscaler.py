"""The HorizontalPodAutoscaler for CPU, step by step as the Kubernetes controller does it."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

TOLERANCE = 0.1


@dataclass
class Hpa:
    min: int
    max: int
    target: float
    up: list[tuple[str, int, int]] = field(default_factory=lambda: [("Percent", 100, 15), ("Pods", 4, 15)])
    down: list[tuple[str, int, int]] = field(default_factory=lambda: [("Percent", 100, 15)])
    up_select: str = "Max"
    down_select: str = "Max"
    up_window: int = 0
    down_window: int = 300


def desired(h: Hpa, pods: int, ready: int, ready_usage: float) -> int:
    """ready_usage is the sum over ready pods of used CPU divided by requested CPU."""
    if not ready:
        return pods  # no metrics, no decision
    ratio = ready_usage / ready / h.target
    if abs(ratio - 1) <= TOLERANCE:
        return pods
    if ratio < 1 or ready == pods:
        return clean_ceil(ratio * ready)
    # Scaling up with pods that are not ready: they count as idle.
    ratio = ready_usage / pods / h.target
    if abs(ratio - 1) <= TOLERANCE or ratio < 1:
        return pods
    return max(pods, clean_ceil(ratio * pods))


def clean_ceil(x: float) -> int:
    return math.ceil(x - 1e-9)


class Scaler:
    """Keeps what the controller remembers: past advice and past steps."""

    def __init__(self, h: Hpa):
        self.h = h
        self.advice: list[tuple[int, int]] = []
        self.moves: list[tuple[int, int]] = []

    def step(self, now: int, pods: int, wanted: int) -> int:
        h = self.h
        keep = max(h.up_window, h.down_window)
        self.advice = [a for a in self.advice if now - a[0] <= keep] + [(now, wanted)]
        if pods > h.max or pods < h.min:
            return self._move(now, pods, min(max(pods, h.min), h.max))
        low = min(n for t, n in self.advice if now - t <= h.up_window)
        high = max(n for t, n in self.advice if now - t <= h.down_window)
        target = low if pods < low else min(pods, high)
        if target > pods:
            target = min(target, self._limit(now, pods, h.up, h.up_select, 1))
        elif target < pods:
            target = max(target, self._limit(now, pods, h.down, h.down_select, -1))
        return self._move(now, pods, min(max(target, h.min), h.max))

    def _move(self, now: int, pods: int, target: int) -> int:
        if target != pods:
            self.moves = [m for m in self.moves if now - m[0] < 1800] + [(now, target - pods)]
        return target

    def _limit(self, now: int, pods: int, policies, select: str, way: int) -> int:
        if select == "Disabled" or not policies:
            return pods
        limits = []
        for kind, value, period in policies:
            start = pods - sum(n for t, n in self.moves if now - t < period and n * way > 0)
            raw = start + way * value if kind == "Pods" else start * (1 + way * value / 100)
            limits.append(clean_ceil(raw) if way > 0 else math.floor(raw))
        widest = max if (select == "Max") == (way > 0) else min
        return max(widest(limits), pods) if way > 0 else min(widest(limits), pods)
