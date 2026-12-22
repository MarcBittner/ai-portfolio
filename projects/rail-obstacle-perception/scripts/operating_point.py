"""Sweep confidence and minimum blob size for v2 on validation frames (seeds disjoint from train and test)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from railperc import evaluate, perceive, sim

FRAMES, VALIDATION_SEED = 300, 700_000
GRID = [(0.55, 4), (0.55, 6), (0.75, 4), (0.75, 6), (0.75, 9), (0.85, 6), (0.9, 9)]

for index, condition in enumerate(sim.CONDITIONS):
    frames = [sim.render(VALIDATION_SEED + 10_000 * index + i, condition) for i in range(FRAMES)]
    probs = [perceive.probabilities("v2", f.image)[0] for f in frames]
    for perceive.MIN_CONFIDENCE, perceive.MIN_PIXELS in GRID:
        found = total = false = empty = 0
        for frame, p in zip(frames, probs):
            fused = perceive.fuse(perceive.camera_detections(p), perceive.lidar_clusters(frame.lidar))
            dets = [d for d in fused if perceive.in_corridor(d)]
            targets = [o for o in frame.obstacles if o.in_corridor]
            total += len(targets)
            found += sum(any(evaluate.matches(d, o) for d in dets) for o in targets)
            empty += not targets
            false += not targets and bool(dets)
        print(f"{condition:6} confidence {perceive.MIN_CONFIDENCE} pixels {perceive.MIN_PIXELS}: "
              f"recall {found / total:.3f}, false brakes per 100 {100 * false / empty:.1f}")
