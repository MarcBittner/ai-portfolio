"""Four made-up sources. Their clips are synthetic sound built here: no recording of anyone."""

import math
import random
from functools import lru_cache

from .audio import measure

SOURCES = {
    "readings": {"name": "Public-domain book readings", "hours": 1800, "usd_per_hour": 0.0,
                 "mix": "ok ok ok ok ok ok ok silence silence noise dup ok ok noise ok silence ok dup ok ok"},
    "studio": {"name": "Licensed studio sessions", "hours": 300, "usd_per_hour": 22.0,
               "mix": "ok ok ok ok ok ok ok ok ok clipped ok ok ok ok ok ok ok ok ok ok"},
    "podcasts": {"name": "Open podcast feeds", "hours": 12000, "usd_per_hour": 0.05,
                 "mix": "ok unlicensed ok unlicensed clipped ok dup unlicensed ok noise ok clipped unlicensed ok ok dup silence unlicensed ok ok"},
    "calls": {"name": "Archived support calls", "hours": 5000, "usd_per_hour": 0.8,
              "mix": "phone upsampled upsampled phone ok noise upsampled phone ok upsampled silence phone upsampled noise ok phone upsampled dup upsampled ok"},
}
SECONDS = 3


def synth(seed: str, kind: str) -> tuple[list[int], int]:
    r = random.Random(seed)
    rate = 8000 if kind == "phone" else 16000
    n = SECONDS * rate
    x = [0.0] * n
    at = r.randrange(rate // 10, rate // 4)
    end = n // 3 if kind == "silence" else n
    poles = [0.0] * 4
    dull = kind == "upsampled"
    while at < end:
        length = min(r.randrange(rate // 12, rate // 4), end - at)
        f0 = r.uniform(95, 230)
        amp = r.uniform(3500, 7500)
        hiss = r.random() < 0.35
        for i in range(length):
            env = math.sin(math.pi * i / length)
            if hiss:
                v = r.uniform(-0.5, 0.5)
                if dull:
                    for k in range(4):
                        poles[k] += 0.3 * (v - poles[k])
                        v = poles[k]
                    v *= 3
            else:
                p = 2 * math.pi * f0 * i / rate
                v = 0.6 * math.sin(p) + 0.3 * math.sin(3 * p) + 0.15 * math.sin(7 * p)
            x[at + i] = amp * env * v
        at += length + r.randrange(rate // 25, rate // 7)
    noise = 1400 if kind == "noise" else (0.6 if dull else 25)
    gain = 14.0 if kind == "clipped" else 1.0
    return [max(-32768, min(32767, int(v * gain + r.gauss(0, noise)))) for v in x], rate


@lru_cache(maxsize=len(SOURCES))
def sample(key: str) -> tuple[dict, ...]:
    clips: list[dict] = []
    good: list[tuple[list[int], int]] = []
    for i, kind in enumerate(SOURCES[key]["mix"].split()):
        if kind == "dup" and good:
            audio, rate = good[0]
            audio = [int(v * 0.6) for v in audio]
        else:
            audio, rate = synth(f"{key}-{i}", kind)
            if kind == "ok":
                good.append((audio, rate))
        licence = "" if kind == "unlicensed" else {"readings": "public domain", "studio": "work for hire",
                                                   "podcasts": "CC BY", "calls": "consent on file"}[key]
        clips.append({"id": f"{key}-{i + 1:03d}", "kind": kind, "licence": licence,
                      "metrics": measure(audio, rate)})
    return tuple(clips)
