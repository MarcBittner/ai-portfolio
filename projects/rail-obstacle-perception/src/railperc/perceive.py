"""ONNX inference, mask decoding, camera and lidar fusion, and the braking decision."""
from __future__ import annotations

import hashlib
import time
from functools import cache
from pathlib import Path

import numpy as np
import onnxruntime as ort

from .sim import CAM_HEIGHT, CLASSES, CORRIDOR_HALF, FOCAL, HORIZON, SIZES, Frame, H, W

ARTIFACTS = Path(__file__).parent / "artifacts"
MODELS = ("v1", "v2")
# Operating point, chosen on validation frames by scripts/operating_point.py, never on the test set.
MIN_PIXELS = 6
MIN_CONFIDENCE = 0.75
DECEL = 1.0
LATENCY_S = 0.5


@cache
def session(model: str) -> ort.InferenceSession:
    if model not in MODELS:
        raise ValueError(f"unknown model {model!r}")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    return ort.InferenceSession(str(ARTIFACTS / f"{model}.onnx"), options, providers=["CPUExecutionProvider"])


def model_hash(model: str) -> str:
    return hashlib.sha256((ARTIFACTS / f"{model}.onnx").read_bytes()).hexdigest()[:12]


def probabilities(model: str, image: np.ndarray) -> tuple[np.ndarray, float]:
    x = image.transpose(2, 0, 1)[None].astype(np.float32)
    start = time.perf_counter()
    logits = session(model).run(None, {"image": x})[0][0]
    ms = (time.perf_counter() - start) * 1000
    e = np.exp(logits - logits.max(0, keepdims=True))
    return e / e.sum(0, keepdims=True), ms


def components(fg: np.ndarray) -> list[list[tuple[int, int]]]:
    todo = set(zip(*(a.tolist() for a in np.nonzero(fg))))
    out = []
    while todo:
        stack = [todo.pop()]
        blob = []
        while stack:
            y, x = stack.pop()
            blob.append((y, x))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    n = (y + dy, x + dx)
                    if n in todo:
                        todo.remove(n)
                        stack.append(n)
        out.append(blob)
    return out


def camera_detections(probs: np.ndarray) -> list[dict]:
    labels = probs.argmax(0)
    out = []
    for blob in components(labels > 0):
        if len(blob) < MIN_PIXELS:
            continue
        ys = np.array([p[0] for p in blob])
        xs = np.array([p[1] for p in blob])
        kind = int(np.bincount(labels[ys, xs]).argmax())
        confidence = float(probs[kind, ys, xs].mean())
        if confidence < MIN_CONFIDENCE:
            continue
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
        if y1 <= HORIZON + 1:
            continue
        distance = min(FOCAL * CAM_HEIGHT / max(y1 - 0.5 - HORIZON, 1.0), 220.0)
        lateral = ((x0 + x1) / 2 - W / 2) * distance / FOCAL
        out.append({"kind": CLASSES[kind], "confidence": round(confidence, 3), "box": [x0, y0, x1, y1],
                    "distance": round(distance, 1), "lateral": round(lateral, 2), "sources": ["camera"]})
    return out


def lidar_clusters(scan: np.ndarray) -> list[dict]:
    out, run = [], []
    for col in range(W + 1):
        value = float(scan[col]) if col < W else 0.0
        if run and value and col - run[-1][0] <= 2 and abs(value - run[-1][1]) < 2.0:
            run.append((col, value))
            continue
        if value == 0.0 and run and col < W and col - run[-1][0] < 2:
            continue
        if len(run) >= 2:
            distance = float(np.median([v for _, v in run]))
            x0, x1 = run[0][0], run[-1][0] + 1
            out.append({"cols": [x0, x1], "distance": round(distance, 1),
                        "lateral": round(((x0 + x1) / 2 - W / 2) * distance / FOCAL, 2)})
        run = [(col, value)] if value else []
    return out


def fuse(camera: list[dict], clusters: list[dict]) -> list[dict]:
    out = [dict(d, sources=list(d["sources"])) for d in camera]
    for c in clusters:
        x0, x1 = c["cols"]
        hit = next((d for d in out if "lidar" not in d["sources"] and min(x1, d["box"][2]) - max(x0, d["box"][0]) > 0
                    and abs(d["distance"] - c["distance"]) < 0.35 * c["distance"]), None)
        if hit:
            hit.update(distance=c["distance"], sources=["camera", "lidar"])
            continue
        v = HORIZON + FOCAL * CAM_HEIGHT / c["distance"]
        top = v - FOCAL * SIZES["person"][1] / c["distance"]
        out.append({"kind": "unclassified", "confidence": 0.5, "box": [x0, max(0, int(top)), x1, min(H, int(v) + 1)],
                    "distance": c["distance"], "lateral": c["lateral"], "sources": ["lidar"]})
    return out


def in_corridor(det: dict) -> bool:
    half = (det["box"][2] - det["box"][0]) * det["distance"] / FOCAL / 2
    return abs(det["lateral"]) - half <= CORRIDOR_HALF


def stopping_distance(speed_kmh: float) -> float:
    v = speed_kmh / 3.6
    return v * LATENCY_S + v * v / (2 * DECEL)


def detect(model: str, frame: Frame, use_lidar: bool) -> dict:
    probs, ms = probabilities(model, frame.image)
    dets = camera_detections(probs)
    if use_lidar:
        dets = fuse(dets, lidar_clusters(frame.lidar))
    for d in dets:
        d["in_corridor"] = in_corridor(d)
    dets.sort(key=lambda d: d["distance"])
    return {"detections": dets, "inference_ms": round(ms, 1)}


def decide(detections: list[dict], speed_kmh: float) -> dict:
    stop = round(stopping_distance(speed_kmh), 1)
    ahead = [d for d in detections if d["in_corridor"]]
    if not ahead:
        return {"action": "PROCEED", "reason": "Nothing detected inside the clearance corridor.", "stopping_m": stop}
    d = ahead[0]
    what = "unclassified obstacle" if d["kind"] == "unclassified" else d["kind"]
    if d["distance"] >= stop:
        return {"action": "BRAKE", "stopping_m": stop,
                "reason": f"{what} at {d['distance']:.0f} m. Stopping needs {stop:.0f} m, so braking now stops short."}
    return {"action": "EMERGENCY", "stopping_m": stop,
            "reason": f"{what} at {d['distance']:.0f} m, closer than the {stop:.0f} m needed to stop."}
