from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from .catalog import LINKS, SYSTEMS
from .plan import LEGACY, build_or_buy, link, plan

app = FastAPI(title="Legacy switch-off desk", docs_url="/docs", redoc_url=None)
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()


class State(BaseModel):
    system: str = Field(max_length=20)
    version: str = Field("", max_length=20)
    owner: str = Field("", max_length=60)
    documented: bool = False
    moved: list[str] = Field(default_factory=list, max_length=40)
    fixed: list[str] = Field(default_factory=list, max_length=10)
    teams: int = Field(2, ge=1, le=4)


class Costs(BaseModel):
    build_weeks: int = Field(36, ge=1, le=260)
    engineers: int = Field(4, ge=1, le=30)
    week_cost: int = Field(3500, ge=500, le=20000)
    upkeep_pct: int = Field(18, ge=0, le=60)
    license_year: int = Field(180000, ge=0, le=5_000_000)
    setup: int = Field(250000, ge=0, le=10_000_000)
    years: int = Field(5, ge=1, le=10)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/inventory")
def inventory():
    return {
        "systems": [{"id": k, "name": n, "state": s, "about": a, "legacy": k in LEGACY} for k, (n, s, a) in SYSTEMS.items()],
        "links": [link(i) for i in LINKS],
    }


@app.post("/api/plan")
def make_plan(state: State):
    try:
        return plan(**state.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/switch-off")
def switch_off(state: State):
    result = make_plan(state)
    if not result["allowed"]:
        return JSONResponse({"detail": "Refused", "blockers": result["blockers"]}, status_code=409)
    return {"detail": f"{result['name']} can be switched off. Keep a read-only copy of its data."}


@app.post("/api/build-or-buy")
def costs(c: Costs):
    return build_or_buy(**c.model_dump())
