import threading
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from orbitfit import checks, fit

app = FastAPI(title="orbit-gradient-fit-demo")
STATIC = Path(__file__).parent / "static"
_lock = threading.Lock()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@lru_cache(maxsize=64)
def _fit(orbits, noise_m, seed):
    return fit.fit(orbits=orbits, noise_km=noise_m / 1000, seed=seed)


@app.get("/api/fit")
def run_fit(
    orbits: int = Query(3, ge=1, le=4),
    noise_m: int = Query(100, ge=10, le=2000),
    seed: int = Query(1, ge=1, le=999),
):
    with _lock:
        try:
            return _fit(orbits, noise_m, seed)
        except (ValueError, OverflowError) as exc:
            raise HTTPException(422, str(exc)) from exc


@app.get("/api/gradients")
def gradients(dt: float = Query(30, ge=10, le=300), method: Literal["rk4", "midpoint", "euler"] = "rk4"):
    with _lock:
        return checks.gradient_check(dt, method)


@app.get("/api/shadow")
def shadow(width_km: float = Query(50, ge=1, le=600), samples: int = Query(360, ge=60, le=4000)):
    return checks.shadow_gradient(width_km, samples)


@app.get("/api/steps")
def steps():
    with _lock:
        return checks.step_table()
