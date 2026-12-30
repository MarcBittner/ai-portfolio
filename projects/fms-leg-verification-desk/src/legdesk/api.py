from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import nav, verify

app = FastAPI(title="LNAV leg verification desk")
PAGE = Path(__file__).with_name("index.html")


class Waypoint(BaseModel):
    name: str = Field(min_length=1, max_length=8)
    lat: float = Field(ge=-85, le=85)
    lon: float = Field(ge=-180, le=180)
    type: Literal["fly-by", "fly-over"] = "fly-by"


class Plan(BaseModel):
    waypoints: list[Waypoint] = Field(min_length=2, max_length=12)
    ground_speed_kt: float = Field(250, ge=60, le=600)
    bank_deg: float = Field(25, ge=5, le=45)
    build: Literal["1.4", "1.5"] = "1.4"


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def page() -> str:
    return PAGE.read_text()


@app.post("/api/plan")
def post_plan(p: Plan) -> dict:
    return nav.plan([w.model_dump() for w in p.waypoints], p.ground_speed_kt, p.bank_deg, p.build)


@app.get("/api/run")
def get_run(build: Literal["1.4", "1.5"] = "1.4", bench: Literal["clean", "stale"] = "clean", added: bool = False) -> dict:
    return verify.run_tests(build, bench, added)


@app.get("/api/trace.csv", response_class=PlainTextResponse)
def get_csv(build: Literal["1.4", "1.5"] = "1.4", bench: Literal["clean", "stale"] = "clean", added: bool = False) -> PlainTextResponse:
    return PlainTextResponse(verify.to_csv(verify.run_tests(build, bench, added)), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=trace.csv", "Cache-Control": "no-store"})


@app.get("/api/mcdc")
def get_mcdc(added: bool = False) -> dict:
    return verify.mcdc(added)
