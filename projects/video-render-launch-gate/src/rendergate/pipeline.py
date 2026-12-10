"""Synthetic render queue: each job tries the primary model, falls back to a hosted provider, and is billed for every attempt."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, replace

PLATFORMS = {"web": ("Web", 900), "ios": ("iOS app", 700), "android": ("Android app", 600), "api": ("Public API", 500)}
BREAKER_TRIPS = 4
BREAKER_PROBE = 12


@dataclass(frozen=True)
class Model:
    name: str
    gpu_seconds: float
    cents_per_gpu_second: float
    seconds: float
    fail: float
    keep: float
    unsafe: float = 0.0


CURRENT = Model("current model", 30, 0.20, 42, 0.012, 0.46)
CANDIDATE = Model("new model", 31, 0.20, 40, 0.012, 0.51)
HOSTED = Model("hosted fallback", 30, 0.38, 55, 0.008, 0.44)


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    story: str
    candidate: Model = CANDIDATE
    outage: float = 0.0
    playback_fail: tuple[str, float] | None = None
    volume: dict | None = None


SCENARIOS = {s.id: s for s in [
    Scenario("ios", "New output format breaks iPhone playback", "The new model writes a video profile that some iPhones cannot play. Renders succeed on the server.", playback_fail=("ios", 0.09)),
    Scenario("clean", "Clean launch", "The new model is a little faster and people keep more of what it makes."),
    Scenario("gpu", "GPU pool runs short", "Capacity for the new model is thin. Many jobs fail over to the hosted provider.", outage=0.34),
    Scenario("cost", "Better videos, twice the GPU time", "People love the output, but each render takes far more GPU time.", candidate=replace(CANDIDATE, gpu_seconds=66, seconds=47, keep=0.55)),
    Scenario("unsafe", "Moderation misses on the new model", "A few outputs that should have been blocked reached users.", candidate=replace(CANDIDATE, unsafe=0.006)),
    Scenario("small", "Android rollout too small to judge", "Only a handful of Android users have the new model so far.", volume={"android": 90}),
]}


def run_arm(model: Model, n: int, rng: random.Random, outage: float = 0.0, playback_fail: float = 0.0, trace: list | None = None) -> dict:
    delivered = fallback = kept = unsafe = playback = 0
    cents = 0.0
    times: list[float] = []
    streak = skipped = 0
    for job in range(n):
        took, used, ok, note = 0.0, model, False, ""
        breaker_open = streak >= BREAKER_TRIPS and skipped < BREAKER_PROBE
        if breaker_open:
            skipped += 1
            note = "breaker open, sent straight to fallback"
        else:
            skipped = 0
            # outages come in bursts, so the breaker has something to react to
            down = outage > 0 and (job % 50) < 50 * outage
            ok = not down and rng.random() >= model.fail
            seconds = model.seconds * math.exp(rng.gauss(0, 0.18))
            took += seconds if ok else 20
            cents += model.gpu_seconds * model.cents_per_gpu_second * (1 if ok else 0.35)
            streak = 0 if ok else streak + 1
            note = "primary ok" if ok else "primary failed, retried on fallback"
        if not ok:
            used = HOSTED
            fallback += 1
            ok = rng.random() >= HOSTED.fail
            took += HOSTED.seconds * math.exp(rng.gauss(0, 0.18))
            cents += HOSTED.gpu_seconds * HOSTED.cents_per_gpu_second
        played = ok and not (used is model and rng.random() < playback_fail)
        playback += ok and not played
        if played:
            delivered += 1
            kept += rng.random() < used.keep
            unsafe += rng.random() < used.unsafe
        times.append(took)
        if trace is not None and len(trace) < 12 and (used is HOSTED or not played or job < 3):
            trace.append({"job": job + 1, "route": note, "served_by": used.name, "seconds": round(took), "result": "delivered" if played else "did not play" if ok else "failed"})
    times.sort()
    return {"n": n, "delivered": delivered, "fallback": fallback, "kept": kept, "unsafe": unsafe, "playback": playback,
            "p95": times[min(n - 1, int(0.95 * n))], "cents": cents / max(delivered, 1)}


def simulate(scenario_id: str, seed: int = 3) -> dict:
    s = SCENARIOS[scenario_id]
    out = {}
    for key, (label, n) in PLATFORMS.items():
        rng = random.Random(f"{scenario_id}:{key}:{seed}")
        size = (s.volume or {}).get(key, n)
        playback = s.playback_fail[1] if s.playback_fail and s.playback_fail[0] == key else 0.0
        trace: list = []
        out[key] = {"label": label, "baseline": run_arm(CURRENT, n, rng), "candidate": run_arm(s.candidate, size, rng, s.outage, playback, trace), "trace": trace}
    return out
