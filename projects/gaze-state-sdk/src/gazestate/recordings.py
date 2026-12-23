"""Invented, seeded recordings. No real eye data."""

import random

RECORDINGS = {
    "lab-reading": {"name": "Lab tracker, 250 Hz, reading", "hz": 250, "kind": "reading"},
    "headset-inspection": {"name": "Headset, 120 Hz, inspecting one gauge", "hz": 120, "kind": "staring"},
    "tablet-search": {"name": "Tablet camera, 60 Hz, searching a screen", "hz": 60, "kind": "search"},
    "headset-blinks": {"name": "Headset, 120 Hz, long blinks and dropouts", "hz": 120, "kind": "blinks"},
    "webcam": {"name": "Laptop webcam, 30 Hz, reading", "hz": 30, "kind": "reading"},
}

HOLD_MS = {"reading": (180, 280), "staring": (500, 900), "search": (90, 160), "blinks": (200, 300)}


def generate(recording_id, seconds=10):
    spec = RECORDINGS[recording_id]
    rng = random.Random(recording_id)
    hz, kind = spec["hz"], spec["kind"]
    step = 1000.0 / hz
    hold_range = HOLD_MS[kind]
    x, y = -10.0, 3.0
    target = (x, y)
    hold_until = rng.uniform(*hold_range)
    lost_until = -1.0
    out = []
    for i in range(int(seconds * hz)):
        t = i * step
        if t >= hold_until:
            if kind == "reading":
                nx, ny = x + rng.uniform(1.5, 3.0), y
                if nx > 10:
                    nx, ny = -10.0, y - 1.5 if y > -5 else 3.0
            elif kind == "staring":
                nx, ny = rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8)
            else:
                nx, ny = rng.uniform(-12, 12), rng.uniform(-7, 7)
            target = (nx, ny)
            hold_until = t + rng.uniform(*hold_range)
        # about 400 deg/s, the order of a real saccade
        dx, dy = target[0] - x, target[1] - y
        dist = (dx * dx + dy * dy) ** 0.5
        reach = 0.4 * step
        if dist <= reach:
            x, y = target
        else:
            x, y = x + dx / dist * reach, y + dy / dist * reach
        if kind == "blinks" and t > lost_until and 2000 <= t % 4000 < 2000 + step:
            lost_until = t + rng.uniform(800, 1100)
        valid = t >= lost_until
        noise = 0.02
        out.append((round(t, 3), round(x + rng.gauss(0, noise), 4), round(y + rng.gauss(0, noise), 4), valid))
    return out
