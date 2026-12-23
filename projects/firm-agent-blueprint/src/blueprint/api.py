from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import adoption, agent, analysis, files
from .firm import CASE_TYPES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="firm-agent-blueprint")


class Plan(BaseModel):
    first_wave: list[str] = Field(default_factory=list, max_length=12)
    shares: dict[str, float] = Field(default_factory=dict)


class Run(BaseModel):
    matter: str
    note: str = Field(max_length=2000)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/map/{case_type}")
def workflow_map(case_type: str):
    if case_type not in CASE_TYPES:
        raise HTTPException(404, "unknown case type")
    return analysis.workflow_map(case_type)


@app.post("/api/plan")
def plan(body: Plan):
    try:
        return analysis.plan(body.first_wave, body.shares)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/samples")
def samples():
    return files.SAMPLES


@app.post("/api/run")
def run(body: Run, request: Request):
    if body.matter not in files.SAMPLES:
        raise HTTPException(404, "unknown matter")
    matter = {**files.SAMPLES[body.matter], "note": body.note}
    return agent.run(matter, visitor=request.client.host if request.client else "")


@app.get("/api/proof")
def proof():
    return agent.check_closed_files()


@app.get("/api/adoption")
def use():
    return adoption.report()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
