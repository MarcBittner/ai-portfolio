"""Seeded synthetic inspection sample: a transmission line or a distribution feeder, the images a
survey took of it, the reviewer's labels, and what a vision model reported. Ground truth is the
reviewer labels; the model output is noisy on purpose (hard classes, false positives, mislabels)."""

from __future__ import annotations

import math
import random
import zlib

CLASSES = {
    "cracked_insulator": {"label": "Cracked insulator", "severity": "high", "recall": 0.90, "shape": (8, 2), "weight": 3},
    "corroded_hardware": {"label": "Corroded hardware", "severity": "medium", "recall": 0.82, "shape": (8, 2), "weight": 4},
    "vegetation_encroachment": {"label": "Vegetation encroachment", "severity": "high", "recall": 0.88,
                                "shape": (8, 2), "weight": 4},
    "bird_nest": {"label": "Bird nest", "severity": "low", "recall": 0.85, "shape": (8, 2), "weight": 3},
    "broken_spacer": {"label": "Broken spacer or damper", "severity": "medium", "recall": 0.55,
                      "shape": (4, 2.6), "weight": 2},
}

DATASETS = {
    "transmission": {"prefix": "T", "assets": 60, "images": 240, "defect_rate": 0.30, "messy": 0.03,
                     "unknown": 0.01, "drift": 0.03, "dup": 0.01, "no_time": 0.01, "kv": (115, 230, 345)},
    "distribution": {"prefix": "P", "assets": 80, "images": 240, "defect_rate": 0.30, "messy": 0.45,
                     "unknown": 0.04, "drift": 0.12, "dup": 0.06, "no_time": 0.10, "kv": (12, 13)},
}
FP_RATE = 0.08
MISLABEL = 0.04


def asset_id(prefix: str, n: int) -> str:
    return f"{prefix}-{n:04d}"


def _messy(rng: random.Random, prefix: str, n: int) -> str:
    return rng.choice([f"{prefix.lower()}{n:04d}", f"{prefix} {n}", f"{prefix}-{n}", f"{prefix}{n}"])


def generate(name: str, seed: int = 0) -> dict:
    cfg = DATASETS[name]
    rng = random.Random(zlib.crc32(name.encode()) * 1009 + seed)
    p, n_assets = cfg["prefix"], cfg["assets"]
    assets = []
    for i in range(1, n_assets + 1):
        assets.append({"id": asset_id(p, i), "lat": round(37.0 + i * 0.0009 + rng.uniform(-0.0002, 0.0002), 6),
                       "lon": round(-120.0 + i * 0.0014 + 0.0006 * math.sin(i / 4), 6),
                       "kv": rng.choice(cfg["kv"])})
    kinds = list(CLASSES)
    weights = [CLASSES[k]["weight"] for k in kinds]
    images, truth, detections = [], {}, []
    injected = {"messy": 0, "unknown": 0, "drift": 0, "dup": 0, "no_time": 0}
    for i in range(1, cfg["images"] + 1):
        a = rng.choice(assets)
        num = int(a["id"].split("-")[1])
        ref, lat, lon = a["id"], a["lat"] + rng.uniform(-0.00008, 0.00008), a["lon"] + rng.uniform(-0.00008, 0.00008)
        if rng.random() < cfg["unknown"]:
            ref = asset_id(p, n_assets + rng.randint(1, 40))
            injected["unknown"] += 1
        elif rng.random() < cfg["messy"]:
            ref = _messy(rng, p, num)
            injected["messy"] += 1
        if rng.random() < cfg["drift"]:
            ang, dist = rng.uniform(0, 2 * math.pi), rng.uniform(140, 400)
            lat += dist * math.cos(ang) / 111_000
            lon += dist * math.sin(ang) / (111_000 * math.cos(math.radians(37)))
            injected["drift"] += 1
        captured = None if rng.random() < cfg["no_time"] else f"2026-09-{rng.randint(1, 28):02d}T{rng.randint(8, 16):02d}:00"
        injected["no_time"] += captured is None
        img = {"image_id": f"IMG-{i:05d}", "asset_ref": ref, "lat": round(lat, 6), "lon": round(lon, 6),
               "captured": captured}
        images.append(img)
        cls = rng.choices(kinds, weights)[0] if rng.random() < cfg["defect_rate"] else None
        truth[img["image_id"]] = cls
        if cls and rng.random() < CLASSES[cls]["recall"]:
            shown = rng.choice([k for k in kinds if k != cls]) if rng.random() < MISLABEL else cls
            a_, b_ = CLASSES[cls]["shape"]
            detections.append(_det(rng, img["image_id"], shown, rng.betavariate(a_, b_)))
        if rng.random() < FP_RATE:
            detections.append(_det(rng, img["image_id"], rng.choice(kinds), rng.betavariate(2, 5)))
        if rng.random() < cfg["dup"]:
            images.append(dict(img))
            detections += [dict(d) for d in detections if d["image_id"] == img["image_id"]]
            injected["dup"] += 1
    return {"name": name, "assets": assets, "images": images, "truth": truth, "detections": detections,
            "injected": injected}


def _det(rng: random.Random, image_id: str, cls: str, conf: float) -> dict:
    return {"image_id": image_id, "cls": cls, "conf": round(conf, 3),
            "box": [rng.randint(0, 3000), rng.randint(0, 2000), rng.randint(40, 300), rng.randint(40, 300)]}
