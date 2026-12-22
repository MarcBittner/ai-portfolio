import threading
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import exact, quantum
from .rules import by_hand, score
from .scenario import DAYS, SHIFTS, Scenario, default_scenario

STATIC = Path(__file__).parent / "static"
SWEEP_PENALTIES = (0.25, 0.5, 1, 2, 4, 8, 16)

app = FastAPI(title="driver-shift-annealing-planner")
# One solve at a time keeps memory flat on a small container.
solving = threading.Lock()


class Run(BaseModel):
    scenario: Scenario
    penalty: float = Field(2.0, gt=0, le=64)
    reads: int = Field(100, ge=1, le=300)
    sweeps: int = Field(1000, ge=10, le=2000)
    seed: int = Field(11, ge=0, le=2**31 - 1)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenario")
def scenario():
    return {"days": DAYS, "shifts": SHIFTS, "scenario": default_scenario()}


@app.post("/api/solve")
def solve(run: Run):
    with solving:
        return {
            "hand": score(run.scenario, by_hand(run.scenario)),
            "annealing": quantum.anneal(run.scenario, run.penalty, run.reads, run.sweeps, run.seed),
            "exact": exact.solve(run.scenario),
        }


@app.post("/api/sweep")
def sweep(run: Run):
    points = []
    with solving:
        for penalty in SWEEP_PENALTIES:
            r = quantum.anneal(run.scenario, penalty, run.reads, run.sweeps, run.seed)
            points.append(
                {
                    "penalty": penalty,
                    "feasible_reads": r["feasible_reads"],
                    "reads": r["reads"],
                    "broken": r["broken"],
                    "against_preference": r["against_preference"],
                }
            )
    return {"points": points}


@app.post("/api/embed")
def embed(run: Run):
    with solving:
        return quantum.embed(run.scenario, run.penalty)


@app.post("/api/lp", response_class=PlainTextResponse)
def lp(run: Run):
    return exact.to_lp(run.scenario)
