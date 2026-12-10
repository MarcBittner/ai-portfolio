from dataclasses import replace
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import baselines, live, score
from .bench import benchmark
from .cases import test_set

app = FastAPI(title="Client agent bake-off")
STATIC = Path(__file__).parent / "static"


class TryIn(BaseModel):
    case_id: str
    note: str = Field(max_length=500)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/benchmark")
def get_benchmark():
    return benchmark()


def _edited(body: TryIn):
    for c in test_set():
        if c.id == body.case_id:
            return replace(c, note=body.note.replace('"', "'"))
    raise HTTPException(404, "unknown case")


def _row(case, name, answer):
    action, amount = answer
    g_action, g_amount = score.guard(case, action, amount)
    return {"name": name, "action": action, "amount": amount,
            "guarded_action": g_action, "guarded_amount": g_amount}


@app.post("/api/try/baselines")
def try_baselines(body: TryIn):
    c = _edited(body)
    return [_row(c, "Hand-written rules", baselines.rules(c)), _row(c, "Decision tree", baselines.classic_ml(c))]


@app.post("/api/try/model")
def try_model(body: TryIn, request: Request):
    c = _edited(body)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    out = live.ask(c, visitor or (request.client.host if request.client else ""))
    if out["ok"]:
        out["guarded_action"], out["guarded_amount"] = score.guard(c, out["action"], out["amount"])
    return out
