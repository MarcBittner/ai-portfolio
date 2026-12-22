"""Synthetic 16 kHz clips: tone bursts stand in for speech on a plant floor."""

import math
import random

RATE = 16000

# name: (title, seconds, [(from_s, to_s)] bursts, background amplitude)
CLIPS = {
    "two-commands": ("Two spoken commands, quiet room", 4.0, [(0.4, 1.3), (2.2, 3.4)], 40),
    "short-pause": ("One command with a short pause", 3.0, [(0.3, 1.1), (1.3, 2.2)], 40),
    "plant-noise": ("One command over machine noise", 3.0, [(0.8, 2.0)], 500),
    "silence": ("Nobody speaking", 2.0, [], 40),
}


def samples(name: str) -> list[int]:
    _, seconds, bursts, noise = CLIPS[name]
    rng = random.Random(name)
    out = []
    for i in range(int(seconds * RATE)):
        t = i / RATE
        value = rng.randint(-noise, noise)
        if any(a <= t < b for a, b in bursts):
            wobble = 0.65 + 0.35 * math.sin(2 * math.pi * 4 * t)
            value += int(7000 * wobble * math.sin(2 * math.pi * 220 * t))
        out.append(value)
    return out


def envelope(pcm: list[int], buckets: int = 200) -> list[float]:
    size = max(1, len(pcm) // buckets)
    return [max(abs(s) for s in pcm[i:i + size]) / 32768 for i in range(0, len(pcm), size)]
