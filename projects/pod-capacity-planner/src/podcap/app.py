from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, plant, rl
from .model import fit

app = FastAPI(title="Pod capacity planner")
STATIC = Path(__file__).parent / "static"


class Question(BaseModel):
    add_kw: float = Field(gt=0, le=120)
    rows: str = Field(default="AB", pattern="^(A|B|AB)$")
    need_n1: bool = True


class Run(Question):
    fault: str = Field(default="none", pattern="^(none|crah|blanking)$")


class Weights(BaseModel):
    energy: float = Field(default=1.0, ge=0, le=5)
    thermal: float = Field(default=1.0, ge=0.1, le=5)
    wear: float = Field(default=1.0, ge=0, le=5)


@lru_cache(maxsize=1)
def model():
    return fit(plant.telemetry())


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/pod")
def pod():
    m, state = model(), plant.today()
    temp, sd = m.inlets(state)
    loads = list(state.loads)
    racks = [{"name": name, "kw": loads[i], "inlet": round(float(temp[i]), 2), "band": round(float(2 * sd[i]), 2),
              "sensor": name in plant.SENSORED, "samples": m.samples[name]} for i, name in enumerate(plant.RACKS)]
    return {
        "racks": racks, "supply": state.supply, "fan": state.fan, "it_kw": sum(loads),
        "cooling_kw": plant.cooling_power_kw(sum(loads), state.supply, state.fan, state.units),
        "cooling_capacity_kw": plant.cooling_capacity_kw(state.supply, state.fan, state.units),
        "row_kw": {"A": sum(loads[:6]), "B": sum(loads[6:])}, "rmse": m.rmse,
        "limits": {"inlet": plant.INLET_LIMIT, "busway": plant.BUSWAY_LIMIT_KW, "rack": plant.RACK_LIMIT_KW,
                   "ups": plant.UPS_LIMIT_KW},
    }


@app.post("/api/ask")
def ask(q: Question):
    return agent.ask(model(), q.add_kw, q.rows, q.need_n1)


@app.post("/api/run")
def run(q: Run):
    return agent.execute(model(), q.add_kw, q.rows, q.need_n1, q.fault)


@lru_cache(maxsize=32)
def _train(energy: float, thermal: float, wear: float):
    return rl.compare(model(), (energy, thermal, wear))


@app.post("/api/train")
def train(w: Weights):
    return _train(round(w.energy, 1), round(w.thermal, 1), round(w.wear, 1))
