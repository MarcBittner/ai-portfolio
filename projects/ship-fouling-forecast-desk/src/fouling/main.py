"""Each call carries the whole fleet, so nothing a visitor enters is kept and a restart loses nothing."""
import math
import os
from dataclasses import asdict
from pathlib import Path
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.types import Scope

from . import ocean, report, voyage
from .model import Fleet, Name
from .sample import sample

app = FastAPI(title="Ship fouling forecast", docs_url=None, redoc_url=None, openapi_url=None)
# One plan can fill a small machine, so a second visitor waits a moment instead.
turn = BoundedSemaphore(1)
MAX_BODY = 300_000


class Report(BaseModel):
    text: Annotated[str, Field(max_length=4000)]
    ports: Annotated[list[Name], Field(min_length=1, max_length=40)]


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    length = request.headers.get("content-length", "")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY):
        return JSONResponse({"reason": "This is too much to send at once."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
def bad_input(_: Request, error: RequestValidationError):
    first = error.errors()[0]
    where: list[str] = []
    for x in first["loc"][1:]:
        if isinstance(x, int) and where:
            where[-1] = f"{where[-1].removesuffix('s')} {x + 1}"
        else:
            where.append(str(x).replace("_", " "))
    limit = {k: f"{v:g}" if isinstance(v, float) else v for k, v in first.get("ctx", {}).items()}
    text = {
        "greater_than_equal": f"must be at least {limit.get('ge')}.", "less_than_equal": f"must be at most {limit.get('le')}.",
        "int_from_float": "must be a whole number.", "string_too_short": "must not be empty.",
        "string_too_long": f"at most {limit.get('max_length')} letters.", "too_long": f"at most {limit.get('max_length')}.",
        "too_short": f"at least {limit.get('min_length')}.", "missing": "is missing.",
    }.get(first["type"], "must be a number." if first["type"].split("_")[0] in ("int", "float", "finite") else first["msg"])
    if first["type"] == "value_error" or len(first["loc"]) < 2:
        return JSONResponse({"reason": first["msg"].removeprefix("Value error, ")}, 422)
    said = ", ".join(where)
    return JSONResponse({"reason": f"{said[0].upper()}{said[1:]}: {text}"}, 422)


@app.exception_handler(report.Unclear)
def unclear(_: Request, error: report.Unclear):
    return JSONResponse({"reason": str(error)}, 422)


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/api/sample")
def get_sample():
    return sample() | {"model": bool(os.environ.get("LLM_GATEWAY_URL", "").strip())}


@app.post("/api/plan")
def plan(fleet: Fleet):
    with turn:
        water = ocean.learn(fleet.ports, fleet.readings)
        month = fleet.ships[0].month
        ports = []
        for p in fleet.ports:
            f = water.forecast(p.name, month)
            used = [r for r in fleet.readings if r.port == p.name and water.status[r.id].state == "used"]
            # Days at rest until an untreated, clean hull reaches the level at which barnacles settle.
            # The range is for one stay, so it holds the luck of that stay as well as what is not known about the port.
            spread = 1.28 * math.hypot(f.sd, ocean.SD_STAY)
            days = [ocean_days(f.mean + z) for z in (0, spread, -spread)]
            ports.append({"name": p.name, "temp": p.temperature(month), "limit": p.limit, "growth": math.exp(f.mean), "days": days[0],
                          "soonest": days[1], "latest": days[2], "readings": len(used), "ships": len({r.ship for r in used})})
        plans = [voyage.plan(water, fleet.ports, s, fleet.costs) for s in fleet.ships]
        return {
            "month": month, "ports": sorted(ports, key=lambda x: x["days"]), "bad_sensors": sorted(water.bad_sensors),
            "readings": [r.model_dump() | asdict(water.status[r.id]) for r in fleet.readings],
            "plans": [asdict(p) for p in plans], "believed": if_believed(fleet, water, plans),
        }


def if_believed(fleet: Fleet, water: ocean.Ocean, plans: list[voyage.Plan]) -> dict | None:
    """What the newest held reading would have done to a ship that goes to the same port."""
    held = next((r for r in reversed(fleet.readings) if water.status[r.id].state == "held"), None)
    if held is None:
        return None
    fooled = ocean.learn(fleet.ports, fleet.readings, believe=held.id)
    worst = None
    for s, now in zip(fleet.ships, plans):
        if held.port in [x.port for x in s.stays]:
            doses = [x.dose for x in voyage.plan(fooled, fleet.ports, s, fleet.costs).stays]
            loss = voyage.price(water, s, doses, fleet.costs) - now.cost
            if doses != [x.dose for x in now.stays] and (worst is None or loss > worst["loss"]):
                worst = {"id": held.id, "ship": s.name, "doses": doses, "loss": loss}
    return worst


def ocean_days(log_rate: float) -> float:
    return -100 * math.log(1 - voyage.SETTLES / 100) / math.exp(log_rate)


@app.post("/api/report")
def read_report(r: Report):
    return report.read(r.text, r.ports)


class Pages(StaticFiles):
    async def get_response(self, path: str, scope: Scope):
        response = await super().get_response(path, scope)
        fixed = path.startswith("assets/") and response.status_code == 200
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if fixed else "no-cache"
        return response


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", Pages(directory=dist, html=True))
