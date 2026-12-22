"""Frozen test set, per-condition metrics, the release gate and data mining."""
from __future__ import annotations

import hashlib

from . import perceive, sim

TEST_SEED = 900_000
POOL_SEED = 500_000
RECALL_FLOOR = 0.90
RECALL_SLACK = 0.02
FALSE_BRAKE_LIMIT = 5.0


def test_frame(condition: str, i: int) -> sim.Frame:
    return sim.render(TEST_SEED + 10_000 * sim.CONDITIONS.index(condition) + i, condition)


def matches(det: dict, o: sim.Obstacle) -> bool:
    u, _ = sim.project(o.lateral, o.distance)
    half = max(2.0, sim.FOCAL * sim.SIZES[o.kind][0] / o.distance / 2)
    x0, _, x1, _ = det["box"]
    return x0 - 2 <= u + half and x1 + 2 >= u - half and abs(det["distance"] - o.distance) <= 0.3 * o.distance


def score(model: str, condition: str, use_lidar: bool, frames: int) -> dict:
    found = total = false_brakes = clear_frames = 0
    for i in range(frames):
        frame = test_frame(condition, i)
        dets = [d for d in perceive.detect(model, frame, use_lidar)["detections"] if d["in_corridor"]]
        targets = [o for o in frame.obstacles if o.in_corridor]
        total += len(targets)
        found += sum(any(matches(d, o) for d in dets) for o in targets)
        if not targets:
            clear_frames += 1
            false_brakes += bool(dets)
    return {"recall": round(found / total, 3), "found": found, "obstacles": total,
            "false_brakes_per_100": round(100 * false_brakes / clear_frames, 1), "empty_frames": clear_frames}


def gate(production: dict, candidate: dict) -> dict:
    rows = []
    for condition in sim.CONDITIONS:
        old, new = production[condition], candidate[condition]
        why = []
        if new["recall"] < RECALL_FLOOR:
            why.append(f"recall below the {RECALL_FLOOR:.0%} floor")
        if new["recall"] < old["recall"] - RECALL_SLACK:
            why.append("worse than production")
        if new["false_brakes_per_100"] > FALSE_BRAKE_LIMIT:
            why.append(f"more than {FALSE_BRAKE_LIMIT:.0f} false brakes per 100 empty frames")
        rows.append({"condition": condition, "passed": not why, "why": why})
    return {"passed": all(r["passed"] for r in rows), "slices": rows}


def uncertainty(model: str, frame: sim.Frame) -> tuple[float, str]:
    probs, _ = perceive.probabilities(model, frame.image)
    camera = perceive.camera_detections(probs)
    fused = perceive.fuse(camera, perceive.lidar_clusters(frame.lidar))
    alone = sum(d["sources"] == ["lidar"] for d in fused)
    p = probs[1:].sum(0)
    unsure = int(((p > 0.2) & (p < 0.8)).sum())
    weak = sum(1 - d["confidence"] for d in camera)
    reasons = []
    if alone:
        reasons.append(f"lidar returns with no camera detection ({alone})")
    if unsure > 10:
        reasons.append(f"{unsure} uncertain pixels")
    if weak > 0.2:
        reasons.append("low-confidence detections")
    return round(2.0 * alone + unsure / 100 + weak, 3), ", ".join(reasons) or "nothing unusual"


def pool_frame(i: int) -> sim.Frame:
    return sim.render(POOL_SEED + i, sim.CONDITIONS[i % len(sim.CONDITIONS)])


def mine(model: str, pool: int, top: int) -> list[dict]:
    ranked = []
    for i in range(pool):
        value, why = uncertainty(model, pool_frame(i))
        ranked.append({"id": i, "condition": sim.CONDITIONS[i % len(sim.CONDITIONS)], "score": value, "why": why})
    return sorted(ranked, key=lambda r: (-r["score"], r["id"]))[:top]


def manifest(ids: list[int]) -> dict:
    ids = sorted(set(ids))
    counts = {c: sum(sim.CONDITIONS[i % len(sim.CONDITIONS)] == c for i in ids) for c in sim.CONDITIONS}
    digest = hashlib.sha256(",".join(map(str, ids)).encode()).hexdigest()[:12]
    return {"version": f"mined-{digest}", "frames": len(ids), "by_condition": counts, "ids": ids}
