from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import analysis

app = FastAPI(title="Drone radar field test desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Needs(BaseModel):
    threat_speed: float = Field(40, ge=1, le=150)
    warning_s: float = Field(60, ge=5, le=600)
    keep_out_m: float = Field(400, ge=0, le=5000)
    rcs_m2: float = Field(0.01, ge=0.0001, le=10)
    min_velocity: float = Field(3, ge=0.1, le=30)
    revisit_s: float = Field(2, ge=0.1, le=30)
    draw_w: float = Field(600, ge=10, le=10000)


class Test(BaseModel):
    needs: Needs = Needs()
    log: str = Field(analysis.SAMPLE_LOG, max_length=20_000)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/api/sample-log")
def sample_log() -> dict:
    return {"log": analysis.SAMPLE_LOG}


@app.post("/api/plan")
def plan(needs: Needs) -> dict:
    values = needs.model_dump()
    return {"requirements": analysis.requirements(values), **analysis.trade_study(values)}


@app.post("/api/test")
def test(body: Test) -> dict:
    needs = body.needs.model_dump()
    try:
        result = analysis.analyse(body.log, needs)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    return {**result, "update": analysis.customer_update(result), "sysml": analysis.sysml(needs, result)}
