"""HTTP API and the single-page console."""
from __future__ import annotations

import base64
import io
import json
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel, Field

from . import evaluate, perceive, run, sim

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Rail obstacle perception")
# One CPU-bound request at a time keeps memory flat on a small host.
busy = threading.Lock()


def _check(model: str, condition: str, kind: str | None = None) -> None:
    if model not in perceive.MODELS:
        raise HTTPException(422, f"model must be one of {perceive.MODELS}")
    if condition not in sim.CONDITIONS:
        raise HTTPException(422, f"condition must be one of {sim.CONDITIONS}")
    if kind is not None and kind not in (*sim.SIZES, "none"):
        raise HTTPException(422, f"obstacle must be one of {(*sim.SIZES, 'none')}")


def _png(frame: sim.Frame) -> str:
    buf = io.BytesIO()
    Image.fromarray((frame.image * 255).astype("uint8")).save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _corridor() -> list[list[float]]:
    edge = perceive.CORRIDOR_HALF
    near, far = 28.0, 190.0
    return [list(sim.project(x, d)) for x, d in ((-edge, near), (-edge, far), (edge, far), (edge, near))]


def _view(frame: sim.Frame, model: str, lidar: bool, speed: float) -> dict:
    result = perceive.detect(model, frame, lidar)
    scan = [[col, round(float(d), 1)] for col, d in enumerate(frame.lidar) if d > 0] if lidar else []
    return {"image": _png(frame), "width": sim.W, "height": sim.H, "corridor": _corridor(), "lidar": scan,
            "truth": [{"kind": o.kind, "distance": round(o.distance, 1), "in_corridor": o.in_corridor}
                      for o in frame.obstacles],
            "model": {"name": model, "hash": perceive.model_hash(model)},
            **result, "decision": perceive.decide(result["detections"], speed)}


@app.get("/health")
def health() -> dict:
    return {"ok": True, "models": {m: perceive.model_hash(m) for m in perceive.MODELS}}


@app.get("/api/frame")
def frame(condition: str = "fog", kind: str = "person", distance: float = 70, model: str = "v2",
          lidar: bool = True, speed: float = 45, seed: int = 11) -> dict:
    _check(model, condition, kind)
    if not 32 <= distance <= 180 or not 5 <= speed <= 80 or not 0 <= seed < 100_000:
        raise HTTPException(422, "distance 32 to 180 m, speed 5 to 80 km/h")
    obstacles = [] if kind == "none" else [sim.Obstacle(kind, distance, 0.2)]
    with busy:
        return _view(sim.render(seed, condition, obstacles), model, lidar, speed)


@app.get("/api/approach")
def approach(condition: str = "fog", kind: str = "person", model: str = "v2", lidar: bool = True,
             speed: float = 45) -> dict:
    _check(model, condition, kind)
    if kind == "none" or not 15 <= speed <= 80:
        raise HTTPException(422, "pick an obstacle and a speed from 15 to 80 km/h")
    with busy:
        return run.approach(model, condition, kind, speed, lidar)


@app.get("/api/scorecard")
def scorecard(lidar: bool = True) -> dict:
    card = json.loads((perceive.ARTIFACTS / "scorecard.json").read_text())
    key = "fused" if lidar else "camera"
    v1, v2 = card["models"]["v1"][key], card["models"]["v2"][key]
    return {"sensors": key, "v1": v1, "v2": v2, "gate": evaluate.gate(v1, v2), "training": card["training"],
            "test_frames_per_condition": card["test_frames_per_condition"],
            "limits": {"recall_floor": evaluate.RECALL_FLOOR, "recall_slack": evaluate.RECALL_SLACK,
                       "false_brakes_per_100": evaluate.FALSE_BRAKE_LIMIT}}


@app.get("/api/queue")
def queue() -> list[dict]:
    return json.loads((perceive.ARTIFACTS / "queue.json").read_text())


@app.get("/api/queue/{item}")
def queue_item(item: int) -> dict:
    if item not in {r["id"] for r in queue()}:
        raise HTTPException(404, "not in the mining queue")
    with busy:
        return _view(evaluate.pool_frame(item), "v1", True, 45)


class Labelled(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=50)


@app.post("/api/dataset")
def dataset(body: Labelled) -> dict:
    allowed = {r["id"] for r in queue()}
    if not set(body.ids) <= allowed:
        raise HTTPException(422, "ids must come from the mining queue")
    return evaluate.manifest(body.ids)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
