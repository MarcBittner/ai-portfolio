import time
from functools import lru_cache
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import fewshot, models
from .data import TEST_PEOPLE
from .metrics import summary
from .signal import features, resample, sequence
from .synth import CAMERAS, WINDOW_SECONDS, drive, person

app = FastAPI(title="Drowsiness model bench", version="1.0.0")
STATIC = Path(__file__).parent / "static"
RUNS = 120


def _check(pid: int, camera: str, model: str) -> None:
    if pid not in TEST_PEOPLE:
        raise HTTPException(422, "pick one of the unseen test people")
    if camera not in CAMERAS:
        raise HTTPException(422, "unknown camera")
    if model not in models.MODELS:
        raise HTTPException(422, "unknown model")


@lru_cache(maxsize=32)
def _drive(pid: int, camera: str):
    windows, labels = drive(person(pid), camera)
    traces = []
    for raw in windows:
        x, present = resample(raw)
        traces.append({
            "openness": np.round(x[::6, 3], 2).tolist(),
            "pupil": np.round(x[::6, 2], 2).tolist(),
            "gaze": np.round(x[::6, 0], 1).tolist(),
            "lost": round(float(1 - present.mean()), 3),
        })
    return (np.stack([sequence(w) for w in windows]), np.stack([features(w) for w in windows]),
            labels, traces)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/overview")
def overview():
    people = [person(i) for i in TEST_PEOPLE]
    return {
        "report": models.report(),
        "models": {k: v["label"] for k, v in models.MODELS.items()},
        "people": [{"pid": p.pid, "name": f"Driver {p.pid}", "age": p.age, "glasses": p.glasses}
                   for p in people],
        "window_seconds": WINDOW_SECONDS,
    }


@app.get("/api/drive")
def get_drive(pid: int = 162, camera: str = "headset", model: str = "cnn"):
    _check(pid, camera, model)
    seqs, feats, labels, traces = _drive(pid, camera)
    start = time.perf_counter()
    prob = models.predict(model, seqs, feats)[0]
    ms = (time.perf_counter() - start) * 1000 / len(labels)
    return {
        "probability": np.round(prob, 3).tolist(),
        "label": labels.tolist(),
        "windows": traces,
        "summary": summary(labels, prob),
        "ms_per_window": round(ms, 2),
    }


class Calibration(BaseModel):
    pid: int
    camera: str = "headset"
    model: str = "cnn"
    shots: int = Field(3, ge=1, le=5)


@app.post("/api/calibrate")
def calibrate(body: Calibration):
    _check(body.pid, body.camera, body.model)
    seqs, feats, labels, _ = _drive(body.pid, body.camera)
    prob = models.predict(body.model, seqs, feats)[0]
    try:
        support = fewshot.pick_support(labels, body.shots, body.pid)
    except ValueError as ex:
        raise HTTPException(409, str(ex)) from ex
    cfg = models.report()["fewshot"]
    adjusted = fewshot.personalise(prob, feats, support, labels, np.array(cfg["scale"]), cfg["weight"])
    rest = np.setdiff1d(np.arange(len(labels)), support)
    return {
        "support": support,
        "probability": np.round(adjusted, 3).tolist(),
        "before": summary(labels[rest], prob[rest]),
        "after": summary(labels[rest], adjusted[rest]),
        "study": cfg["test"],
    }


class Release(BaseModel):
    model: str = "cnn"
    variant: str = "int8"
    budget_ms: float = Field(10, gt=0, le=1000)
    max_kb: int = Field(100, gt=0, le=100000)
    max_missed: float = Field(0.25, ge=0, le=1)


@app.post("/api/release")
def release(body: Release):
    try:
        models.path(body.model, body.variant)
    except KeyError as ex:
        raise HTTPException(422, f"no package: {ex.args[0]}") from ex
    variants = models.report()["models"][body.model]["variants"]
    r, base = variants[body.variant], variants["float32"]

    seqs, feats, _, _ = _drive(TEST_PEOPLE[0], "headset")
    times = []
    for i in range(RUNS):
        j = i % len(seqs)
        start = time.perf_counter()
        models.predict(body.model, seqs[j : j + 1], feats[j : j + 1], body.variant)
        times.append((time.perf_counter() - start) * 1000)
    p95 = float(np.percentile(times, 95))

    worst_name, worst = max(r["groups"].items(), key=lambda kv: kv[1]["missed_drowsy"])
    drop = base["auc"] - r["auc"]
    checks = [
        {"check": "Ranking quality on unseen people (AUC at least 0.85)", "value": f"{r['auc']:.3f}",
         "passed": r["auc"] >= 0.85},
        {"check": "Loss against the float32 build (at most 0.01 AUC)", "value": f"{drop:.3f}",
         "passed": drop <= 0.01},
        {"check": f"Missed drowsy windows in the worst group (at most {body.max_missed:.0%})",
         "value": f"{worst['missed_drowsy']:.0%} ({worst_name})",
         "passed": worst["missed_drowsy"] <= body.max_missed},
        {"check": f"Binary size (at most {body.max_kb} KB)", "value": f"{r['kb']} KB",
         "passed": r["kb"] <= body.max_kb},
        {"check": f"95th percentile time per window on this server (at most {body.budget_ms:g} ms)",
         "value": f"{p95:.2f} ms", "passed": p95 <= body.budget_ms},
    ]
    passed = all(c["passed"] for c in checks)
    manifest = {
        "model": body.model,
        "variant": body.variant,
        "sha256": models.sha256(body.model, body.variant),
        "input": models.MODELS[body.model]["input"],
        "window_seconds": WINDOW_SECONDS,
        "auc_unseen_people": r["auc"],
        "decision": "release" if passed else "hold",
    }
    return {"checks": checks, "decision": manifest["decision"], "manifest": manifest,
            "download": f"/api/models/{body.model}/{body.variant}.onnx"}


@app.get("/api/models/{model}/{variant}.onnx")
def download(model: str, variant: str):
    try:
        p = models.path(model, variant)
    except KeyError as ex:
        raise HTTPException(404, "no such package") from ex
    return FileResponse(p, filename=p.name, media_type="application/octet-stream")
