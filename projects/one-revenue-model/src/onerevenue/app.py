from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from .cost import Assumptions, estimate
from .data import MONTHS
from .reports import REPORTS
from .warehouse import FAULTS, Warehouse

app = FastAPI(title="one-revenue-model")
warehouse = Warehouse()
Month = Literal[tuple(MONTHS)]


def act(month: str, fn=None):
    with warehouse.lock:
        try:
            extra = fn() if fn else None
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
        return {**warehouse.state(month), **({"investigation": extra} if extra else {})}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "web" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state(month: Month = MONTHS[-1]):
    return act(month)


@app.post("/api/retire/{report}")
def retire(report: Literal[tuple(REPORTS)], month: Month = MONTHS[-1]):
    return act(month, lambda: warehouse.retire(report, month))


@app.post("/api/break/{fault}")
def break_feed(fault: Literal[tuple(FAULTS)], month: Month = MONTHS[-1]):
    return act(month, lambda: warehouse.break_feed(fault))


@app.post("/api/investigate")
def investigate(month: Month = MONTHS[-1]):
    return act(month, warehouse.investigate)


@app.post("/api/fix")
def fix(month: Month = MONTHS[-1]):
    return act(month, warehouse.apply_fix)


@app.post("/api/reset")
def reset(month: Month = MONTHS[-1]):
    return act(month, warehouse.reset)


@app.post("/api/cost")
def cost(a: Assumptions):
    return estimate(a)
