"""Scripted 30-minute open-mic room: steady chatter with three moments the audience reacts to."""

from __future__ import annotations

import random

ROOM_ID = "open-mic"
LIVE_ID = "live-now"
DURATION_S = 1800
KINDS = ("clap", "laugh", "heart", "fire")
MOMENTS = [(250, 12, 40, "laugh"), (750, 15, 55, "clap"), (1265, 10, 65, "fire")]
LISTENERS = 900


def reactions(seed: int = 4) -> list[tuple[str, str, str, str, int]]:
    rng = random.Random(seed)
    rows: list[tuple[str, str, str, str, int]] = []

    def add(offset_ms: int, kind: str) -> None:
        u = f"u{rng.randrange(LISTENERS)}"
        rows.append((ROOM_ID, u, f"seed-{len(rows)}", kind, offset_ms))

    for _ in range(int(DURATION_S * 1.1)):
        add(rng.randrange(DURATION_S * 1000), rng.choice(KINDS))
    for center, spread, n, kind in MOMENTS:
        for _ in range(n * 6):
            add(int(max(0, min(DURATION_S - 1, rng.gauss(center, spread / 2))) * 1000), rng.choice((kind, kind, "heart")))
    return rows
