"""Three-step pipeline (prepare, train, evaluate) with content-hashed, cached artifacts."""

import hashlib
import json
import math
import random
import struct
import time

STEPS = ("prepare", "train", "evaluate")
BASELINE = {"seed": 7, "n": 700, "impute": "mean", "precision": "float64", "lr": 0.3, "epochs": 120}
KEYS = {"prepare": ("seed", "n", "impute"), "train": ("precision", "lr", "epochs"), "evaluate": ()}
CACHE: dict[str, dict] = {}


class StepFailed(Exception):
    def __init__(self, step: str, why: str):
        super().__init__(f"{step} failed: {why}")
        self.step = step


def digest(step: str, cfg: dict, upstream: str) -> str:
    keep = {k: cfg[k] for k in KEYS[step]}
    raw = json.dumps([step, keep, upstream], sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:12]


def f32(x: float) -> float:
    return struct.unpack("f", struct.pack("f", x))[0]


def sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


def make_rows(seed: int, n: int) -> list[dict]:
    """Synthetic patients. Older patients miss the lab value far more often."""
    rnd = random.Random(seed)
    rows = []
    for _ in range(n):
        age = rnd.gauss(52, 14)
        bp, lab, bmi = rnd.gauss(130, 15), rnd.gauss(5.5, 1.2), rnd.gauss(27, 4)
        risk = 0.04 * (age - 52) + 0.03 * (bp - 130) + 0.9 * (lab - 5.5) + 0.05 * (bmi - 27)
        label = 1 if risk + rnd.gauss(0, 0.8) > 0 else 0
        miss = rnd.random() < (0.35 if age >= 55 else 0.05)
        rows.append({"age": age, "bp": bp, "lab": None if miss else lab, "bmi": bmi, "y": label})
    return rows


def prepare(cfg: dict) -> dict:
    rows = make_rows(cfg["seed"], cfg["n"])
    observed = [r["lab"] for r in rows if r["lab"] is not None]
    mean = math.fsum(observed) / len(observed)
    out = []
    for r in rows:
        lab = r["lab"]
        if lab is None:
            if cfg["impute"] == "drop":
                continue
            lab = mean if cfg["impute"] == "mean" else 0.0
        out.append({**r, "lab": lab})
    cut = int(len(out) * 0.7)
    return {"train": out[:cut], "test": out[cut:], "rows": len(out), "dropped": cfg["n"] - len(out)}


def vec(r: dict) -> list[float]:
    return [(r["age"] - 52) / 14, (r["bp"] - 130) / 15, (r["lab"] - 5.5) / 1.2, (r["bmi"] - 27) / 4]


def train(data: dict, cfg: dict) -> dict:
    w, b = [0.0] * 4, 0.0
    cast = f32 if cfg["precision"] == "float32" else float
    rows = [(vec(r), r["y"]) for r in data["train"]]
    for _ in range(cfg["epochs"]):
        gw, gb = [0.0] * 4, 0.0
        for x, y in rows:
            e = sigmoid(sum(wi * xi for wi, xi in zip(w, x, strict=True)) + b) - y
            gw = [g + e * xi for g, xi in zip(gw, x, strict=True)]
            gb += e
        w = [cast(wi - cfg["lr"] * g / len(rows)) for wi, g in zip(w, gw, strict=True)]
        b = cast(b - cfg["lr"] * gb / len(rows))
        if not all(math.isfinite(v) for v in (*w, b)) or max(abs(v) for v in w) > 50:
            raise StepFailed("train", "weights diverged (learning rate too high for this data)")
    return {"w": w, "b": b}


def auc(scores: list[float], labels: list[int]) -> float:
    pos = [s for s, y in zip(scores, labels, strict=True) if y]
    neg = [s for s, y in zip(scores, labels, strict=True) if not y]
    if not pos or not neg:
        return 0.5
    wins = math.fsum(1.0 if p > q else 0.5 if p == q else 0.0 for p in pos for q in neg)
    return wins / (len(pos) * len(neg))


def evaluate(data: dict, model: dict) -> dict:
    def metrics(rows: list[dict]) -> dict:
        p = [sigmoid(sum(w * x for w, x in zip(model["w"], vec(r), strict=True)) + model["b"])
             for r in rows]
        y = [r["y"] for r in rows]
        return {"n": len(rows),
                "accuracy": sum((s > 0.5) == bool(t) for s, t in zip(p, y, strict=True)) / len(rows),
                "auc": auc(p, y),
                "brier": math.fsum((s - t) ** 2 for s, t in zip(p, y, strict=True)) / len(rows)}
    test = data["test"]
    return {"all": metrics(test), "under_55": metrics([r for r in test if r["age"] < 55]),
            "over_55": metrics([r for r in test if r["age"] >= 55])}


def run(cfg: dict, fail_at: str | None = None) -> dict:
    """Run the steps; a step whose hash is cached is reused, so a re-run resumes where it died."""
    log, upstream, data, model, result = [], "", None, None, None
    for step in STEPS:
        h = digest(step, cfg, upstream)
        hit = h in CACHE
        t0 = time.perf_counter()
        try:
            if fail_at == step and not hit:
                raise StepFailed(step, "injected failure (the worker was killed)")
            if hit:
                art = CACHE[h]
            elif step == "prepare":
                art = prepare(cfg)
            elif step == "train":
                art = train(data, cfg)
            else:
                art = evaluate(data, model)
        except StepFailed as e:
            log.append({"step": step, "hash": h, "status": "failed", "why": str(e)})
            return {"ok": False, "log": log, "failed_step": step, "metrics": None}
        CACHE[h] = art
        log.append({"step": step, "hash": h, "status": "cached" if hit else "ran",
                    "ms": round((time.perf_counter() - t0) * 1000)})
        upstream = h
        data, model, result = (art, model, result) if step == "prepare" else \
            (data, art, result) if step == "train" else (data, model, art)
    return {"ok": True, "log": log, "failed_step": None, "metrics": result,
            "rows": data["rows"], "dropped": data["dropped"], "model_hash": log[1]["hash"]}
