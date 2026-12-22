"""Approach run: drive towards one obstacle and record when the tracker first confirms it."""
from __future__ import annotations

from . import perceive, sim

STEP_S = 0.5
CONFIRM = 2
WINDOW = 3


class Tracker:
    """An obstacle is confirmed after CONFIRM sightings within the last WINDOW frames, matched by position."""

    def __init__(self) -> None:
        self.tracks: list[dict] = []

    def update(self, detections: list[dict], closing_m: float) -> list[dict]:
        for t in self.tracks:
            t["distance"] -= closing_m
            t["hits"] = t["hits"][-(WINDOW - 1):] + [0]
        for d in detections:
            gate = max(8.0, 0.15 * d["distance"])
            near = [t for t in self.tracks if t["hits"][-1] == 0 and abs(t["distance"] - d["distance"]) <= gate
                    and abs(t["lateral"] - d["lateral"]) <= 1.2]
            if near:
                t = min(near, key=lambda t: abs(t["distance"] - d["distance"]))
                t.update(distance=d["distance"], lateral=d["lateral"], kind=d["kind"])
                t["hits"][-1] = 1
            else:
                self.tracks.append({"distance": d["distance"], "lateral": d["lateral"], "kind": d["kind"], "hits": [1]})
        self.tracks = [t for t in self.tracks if any(t["hits"]) and t["distance"] > 0]
        return [t for t in self.tracks if sum(t["hits"]) >= CONFIRM]


def approach(model: str, condition: str, kind: str, speed_kmh: float, use_lidar: bool, seed: int = 7,
             start_m: float = 170.0) -> dict:
    if kind not in sim.SIZES:
        raise ValueError(f"unknown obstacle {kind!r}")
    closing = speed_kmh / 3.6 * STEP_S
    stop = perceive.stopping_distance(speed_kmh)
    tracker, frames, confirmed_at = Tracker(), [], None
    distance, i = start_m, 0
    while distance > 32.0:
        frame = sim.render(seed + i, condition, [sim.Obstacle(kind, distance, 0.2)])
        dets = [d for d in perceive.detect(model, frame, use_lidar)["detections"] if d["in_corridor"]]
        confirmed = tracker.update(dets, closing)
        hit = any(abs(t["distance"] - distance) <= max(10.0, 0.2 * distance) for t in confirmed)
        frames.append({"true_m": round(distance, 1), "seen": bool(dets), "confirmed": hit})
        if hit and confirmed_at is None:
            confirmed_at = round(distance, 1)
        distance -= closing
        i += 1
    return {"frames": frames, "confirmed_at_m": confirmed_at, "stopping_m": round(stop, 1),
            "stops_in_time": confirmed_at is not None and confirmed_at >= stop}
