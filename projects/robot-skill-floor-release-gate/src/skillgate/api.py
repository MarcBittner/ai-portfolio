import os
import threading
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import gate, sim

Condition = Literal["standard", "heavy", "stiff", "light", "busy"]


class Choice(BaseModel):
    training: Literal["nominal", "randomized"] = "nominal"
    model: Literal["full", "compressed"] = "full"
    collected: list[Condition] = Field(default_factory=list, max_length=5)


class Evaluate(Choice):
    bar: Literal[80, 85, 90] = 85


class Trial(Choice):
    mass: float = Field(ge=1, le=20)
    friction: float = Field(ge=0, le=30)
    extra_delay: int = Field(ge=0, le=120)


TOUR_PATH = [("nominal", "full", []), ("randomized", "full", []), ("randomized", "compressed", []),
             ("randomized", "compressed", ["heavy"]), ("randomized", "compressed", ["heavy", "stiff"])]


@asynccontextmanager
async def lifespan(_):
    threading.Thread(target=lambda: [gate.evaluate(*step, 85) for step in TOUR_PATH], daemon=True).start()
    yield


app = FastAPI(title="Robot skill floor release gate", docs_url=None, redoc_url=None, lifespan=lifespan)


@app.middleware("http")
async def no_store(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/site")
def site():
    return {"conditions": {k: {f: v[f] for f in ("name", "note", "mass", "friction", "extra_delay")} for k, v in gate.CONDITIONS.items()},
            "models": {k: gate.compute(k) for k in gate.MODELS},
            "latency_budget_ms": gate.LATENCY_BUDGET_MS, "power_budget_w": gate.POWER_BUDGET_W,
            "cost": {"teleop_hours": gate.TELEOP_HOURS, "teleop_rate": gate.TELEOP_RATE, "gpu_hours": gate.GPU_HOURS, "gpu_rate": gate.GPU_RATE}}


@app.post("/api/evaluate")
def evaluate(body: Evaluate):
    return gate.evaluate(body.training, body.model, body.collected, body.bar)


@app.post("/api/trial")
def trial(body: Trial):
    policy, _ = sim.train(gate.training_worlds(body.training, body.collected))
    chip = gate.compute(body.model)
    trace: list = []
    placed, too_fast, seconds = sim.episode(policy, body.mass, body.friction, chip["latency_ms"] + body.extra_delay, chip["noise_m"], 1, trace)
    return {"placed": placed, "too_fast": too_fast, "seconds": round(seconds, 2) if placed else None,
            "peak_speed": round(max(abs(v) for _, v in trace), 2), "speed_limit": sim.SPEED_LIMIT, "target": sim.TARGET,
            "path": [x for x, _ in trace]}


dist = os.environ.get("WEB_DIST")
if dist and os.path.isdir(dist):
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
