from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import fleet, plan

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Phone server restart check")


class Plan(BaseModel):
    at_once: int = Field(ge=1, le=24, strict=True)
    start: int = Field(ge=0, lt=fleet.STARTS, strict=True)
    dc_failure: bool = False
    rent: bool = False


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/fleet")
def get_fleet():
    return {
        "places": [{"name": p.name, "servers": p.servers, "share": p.share} for p in fleet.PLACES],
        "lines_per_server": fleet.LINES_PER_SERVER,
        "restart_minutes": fleet.RESTART_MINUTES,
        "rent_limit": fleet.RENT_LIMIT,
        "week": list(fleet.CALLS),
        "starts": [fleet.label((fleet.FIRST_START + i) * 60) for i in range(fleet.STARTS)],
        "first_start": fleet.FIRST_START,
        "price": {"per_hour": fleet.PRICE_PER_HOUR, "name": fleet.PRICE_NAME, "url": fleet.PRICE_URL,
                  "read": fleet.PRICE_READ},
    }


@app.post("/api/check")
def post_check(p: Plan):
    return plan.check(p.at_once, p.start, p.dc_failure, p.rent)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
