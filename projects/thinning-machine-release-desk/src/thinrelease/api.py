import os
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import brief, fleet, plan
from .vision import RELEASES

WEB = Path(os.environ.get("WEB_DIR") or Path(__file__).resolve().parents[2] / "web")
Release = Literal["3.0", "3.1", "3.2"]
Team = Field(0, ge=0, le=4)



def _warm() -> None:
    fleet.field()
    for release in RELEASES:
        fleet.release_check(release)


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=_warm, daemon=True).start()
    yield


app = FastAPI(title="Thinning machine release desk", lifespan=lifespan)
_calls: deque[float] = deque()


class Plan(BaseModel):
    hardware: int = Team
    embedded: int = Team
    vision: int = Team
    data: int = Team
    app: int = Team
    field: int = Team
    invest_pct: int = Field(30, ge=0, le=60)

    def run(self) -> dict:
        return plan.schedule(self.model_dump(exclude={"invest_pct"}), self.invest_pct)


class BriefRequest(BaseModel):
    release: Release = "3.1"
    plan: Plan = Plan()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/field")
def get_field():
    return fleet.field()


@app.get("/api/stem")
def get_stem(machine: str, index: int = Query(0, ge=0, lt=fleet.STEMS_PER_PLOT), release: Release = "3.0"):
    if machine not in {m["id"] for m in fleet.MACHINES}:
        raise HTTPException(404, "Unknown machine")
    s = fleet.stem(machine, index, release)
    return {**s, "release": release, "limit_in": fleet.DIAMETER_LIMIT_IN}


@app.get("/api/releases")
def get_releases():
    return [{"id": k, "label": v["label"]} for k, v in RELEASES.items() if k != "3.0"]


@app.get("/api/release")
def get_release(release: Release = "3.1"):
    return {**fleet.release_check(release), "installed": fleet.release_check("3.0")["rows"], "gate": fleet.GATE,
            "rollout": fleet.rollout(release)}


@app.post("/api/plan")
def post_plan(body: Plan):
    return body.run()


@app.post("/api/brief")
def post_brief(body: BriefRequest, request: Request):
    check = fleet.release_check(body.release)
    season = body.plan.run()
    lines = brief.facts(fleet.field(), check, season)
    now = time.monotonic()
    while _calls and now - _calls[0] > 3600:
        _calls.popleft()
    if len(_calls) >= 120:
        return {"ask": brief.template(body.release, check["ships"], season), "source": "Built from the facts, no model",
                "checked": "Hourly model limit reached", "facts": lines}
    _calls.append(now)
    visitor = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "")
    return brief.write(lines, body.release, check["ships"], season, visitor)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
