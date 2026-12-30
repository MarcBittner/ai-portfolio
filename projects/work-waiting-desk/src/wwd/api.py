from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import core
from .data import FLOWS

app = FastAPI(title="Work waiting desk", docs_url="/docs", redoc_url=None)
STATIC = Path(__file__).parent / "static"


class Log(BaseModel):
    csv: str = Field(max_length=core.MAX_CSV)


class Decisions(BaseModel):
    decisions: dict[str, str] = Field(max_length=100)


@app.exception_handler(core.BadInput)
def bad_input(_: Request, exc: core.BadInput):
    return JSONResponse({"error": exc.detail}, status_code=422)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    return JSONResponse(
        {"error": {"field": str(first["loc"][-1]), "row": None, "message": first["msg"]}},
        status_code=422,
    )


def _known(flow_id: str) -> str:
    if flow_id not in FLOWS:
        raise HTTPException(404, "No such process")
    return flow_id


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/flows")
def flows():
    return [{"id": i, **{k: f[k] for k in ("team", "name", "item", "guess", "slow", "source", "target")},
             "steps": [s[0] for s in f["steps"]]} for i, f in FLOWS.items()]


@app.get("/api/flows/{flow_id}/measure")
def measure(flow_id: str):
    return core.measure_flow(_known(flow_id))


@app.get("/api/flows/{flow_id}/run")
def run(flow_id: str):
    return core.run_queue(_known(flow_id))


@app.get("/api/flows/{flow_id}/impact")
def impact(flow_id: str, minutes: float = Query(6, ge=1, le=120)):
    return core.impact(_known(flow_id), minutes)


@app.post("/api/flows/{flow_id}/handoff")
def handoff(flow_id: str, body: Decisions):
    return core.handoff(_known(flow_id), body.decisions)


@app.post("/api/analyze")
def analyze(body: Log):
    return core.measure(core.parse_log(body.csv))
