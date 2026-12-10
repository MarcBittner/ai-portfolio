"""The extension point: anything with a ModelSpec and a predict() runs on the same pipeline.

A customer model is a class plus @register. The scheduler reads only the spec (memory and
timing profile) and the store reads only the returned document.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from typing import Protocol

from .dataset import H, Sample, W


@dataclass(frozen=True)
class ModelSpec:
    name: str
    version: str
    task: str
    ms_per_image: float
    batch_overhead_ms: float
    gb_per_image: float
    weights_gb: float
    load_s: float
    note: str

    @property
    def key(self) -> str:
        return f"{self.name}@{self.version}"


class Model(Protocol):
    spec: ModelSpec

    def predict(self, frame: Sample) -> dict: ...


REGISTRY: dict[str, Model] = {}


def register(cls: type) -> type:
    model = cls()
    missing = [a for a in ("spec", "predict") if not hasattr(model, a)]
    if missing:
        raise TypeError(f"{cls.__name__} is not a model: missing {', '.join(missing)}")
    REGISTRY[model.spec.name] = model
    return cls


def describe() -> list[dict]:
    return [asdict(m.spec) | {"key": m.spec.key} for m in REGISTRY.values()]


def _components(mask: list[bool]) -> list[list[int]]:
    seen = [False] * len(mask)
    out = []
    for start, on in enumerate(mask):
        if not on or seen[start]:
            continue
        seen[start] = True
        stack, blob = [start], []
        while stack:
            p = stack.pop()
            blob.append(p)
            x, y = p % W, p // W
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                q = ny * W + nx
                if 0 <= nx < W and 0 <= ny < H and mask[q] and not seen[q]:
                    seen[q] = True
                    stack.append(q)
        out.append(blob)
    return out


def _detect(px: bytes, min_chroma: float, relative: bool) -> list[dict]:
    mask, chroma = [], []
    for i in range(W * H):
        r, g, b = px[3 * i], px[3 * i + 1], px[3 * i + 2]
        hi, lo = max(r, g, b), min(r, g, b)
        c = (hi - lo) / (hi + 1) if relative else (hi - lo) / 255
        chroma.append(c)
        mask.append(c > min_chroma)
    found = []
    for blob in _components(mask):
        if len(blob) < 9:
            continue
        xs, ys = [p % W for p in blob], [p // W for p in blob]
        x, y = min(xs), min(ys)
        w, h = max(xs) - x + 1, max(ys) - y + 1
        rs = sum(px[3 * p] for p in blob)
        gs = sum(px[3 * p + 1] for p in blob)
        bs = sum(px[3 * p + 2] for p in blob)
        if bs > rs and bs > gs:
            label = "vehicle"
        elif gs > 0.75 * rs and gs > 1.3 * bs:
            label = "sign"
        else:
            label = "pedestrian"
        strength = sum(chroma[p] for p in blob) / len(blob)
        fill = len(blob) / (w * h)
        conf = round(max(0.05, min(0.99, 0.35 + strength * 0.8)) * fill, 2)
        found.append({"label": label, "confidence": conf, "box": [x, y, w, h]})
    return found


@register
class SmallDetector:
    spec = ModelSpec(
        "detector-small", "1.4", "detection", 11, 90, 0.14, 1.2, 8,
        "Fixed colour threshold. Fast, and blind on dim or hazy frames.",
    )

    def predict(self, frame: Sample) -> dict:
        return {"detections": _detect(frame.pixels, 0.30, relative=False)}


@register
class LargeDetector:
    spec = ModelSpec(
        "detector-large", "2.0", "detection", 34, 140, 0.42, 4.8, 21,
        "Brightness-normalised threshold. About three times the GPU time, holds up at night.",
    )

    def predict(self, frame: Sample) -> dict:
        threshold = 0.12 if frame.condition == "fog" else 0.30
        return {"detections": _detect(frame.pixels, threshold, relative=True)}


@register
class GridEmbedder:
    spec = ModelSpec(
        "embedder-grid", "1.0", "embeddings", 6, 70, 0.08, 0.9, 6,
        "Mean colour of a 4x3 grid as a unit vector, for similar-frame search.",
    )

    def predict(self, frame: Sample) -> dict:
        vec = []
        for gy in range(3):
            for gx in range(4):
                cell = [0, 0, 0]
                for y in range(gy * H // 3, (gy + 1) * H // 3):
                    for x in range(gx * W // 4, (gx + 1) * W // 4):
                        for k in range(3):
                            cell[k] += frame.pixels[(y * W + x) * 3 + k]
                total = sum(cell) or 1
                vec.extend((c / total) - 1 / 3 for c in cell)
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        return {"embedding": [round(v / norm, 4) for v in vec]}


@register
class CustomerGlareCheck:
    """The example customer plug-in: this class is the whole integration."""

    spec = ModelSpec(
        "custom-low-light", "0.1", "tagging", 2, 30, 0.02, 0.1, 2,
        "A customer plug-in: tags frames too dark to trust.",
    )

    def predict(self, frame: Sample) -> dict:
        mean = sum(frame.pixels) / len(frame.pixels)
        return {"low_light": mean < 60, "mean_brightness": round(mean, 1)}


def content_hash(frame: Sample) -> str:
    return hashlib.sha1(frame.pixels, usedforsecurity=False).hexdigest()[:12]
