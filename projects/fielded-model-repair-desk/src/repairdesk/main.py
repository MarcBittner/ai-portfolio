import logging
import re
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Thread
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

STATIC = Path(__file__).parent / "static"
MAX_BODY = 3_000_000
Share = Field(ge=0, le=1)


def warm_up():
    """The numeric libraries load here, after the port is open, so that a cold start answers at once."""
    try:
        from . import sites

        for site in sites.SITES.values():
            sites.look(site, 0.8, 0.02)
    except Exception:
        logging.getLogger("uvicorn.error").exception("warm-up failed")


@asynccontextmanager
async def lifespan(_: FastAPI):
    Thread(target=warm_up, daemon=True).start()
    yield


app = FastAPI(title="Fielded model repair desk", lifespan=lifespan)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Content-Length is required."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "At most 3 MB per request."}, 413)
    return await call_next(request)


class Limits(BaseModel):
    floor: float = Field(0.8, ge=0.5, le=0.99, allow_inf_nan=False)
    home_loss: float = Field(0.02, ge=0, le=0.2, allow_inf_nan=False)


class Own(BaseModel):
    gain: float = Field(1, ge=0.2, le=2.5, allow_inf_nan=False)
    offset: float = Field(0, ge=-0.4, le=0.4, allow_inf_nan=False)
    noise: float = Field(0, ge=0, le=0.2, allow_inf_nan=False)
    mix: list[float] = Field([34, 30, 8, 28], min_length=4, max_length=4)
    refit: float = Field(0, ge=0, le=1, allow_inf_nan=False)
    fades: bool = False

    @field_validator("mix")
    @classmethod
    def usable(cls, v):
        if any(not 0 <= share <= 100 for share in v) or sum(v) <= 0:
            raise ValueError("each share must be 0 to 100, and one must be above 0")
        return v


class Case(Limits):
    site: str = Field(max_length=20)
    own: Own | None = None


class Rounds(Case):
    rounds: int = Field(1, ge=1, le=4)


class Ship(Rounds):
    repair: Literal["leave", "feed", "mix", "both", "retrain", "tune"] | None = None
    reason: str = Field("", max_length=300)


class Tables(Limits):
    home_csv: str = Field(max_length=1_000_000)
    field_csv: str = Field(max_length=1_000_000)


def find(case: Case):
    from . import sites
    from .chips import Conditions

    if case.site == "own":
        o = case.own or Own()
        return sites.own_site(Conditions(o.gain, o.offset, o.noise, 0, tuple(o.mix), o.refit), o.fades)
    if case.site not in sites.SITES:
        raise HTTPException(404, "There is no such feed.")
    return sites.SITES[case.site]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/board")
def board(limits: Limits):
    from . import sites

    rows = [sites.look(s, limits.floor, limits.home_loss) for s in sites.SITES.values()]
    return {"sites": sorted(rows, key=lambda r: -r["monitor"]["drift"])}


@app.post("/api/case")
def case(body: Case):
    from . import sites

    site = find(body)
    return {**sites.look(site, body.floor, body.home_loss), "pictures": sites.pictures(site)}


@app.post("/api/repairs")
def repairs(body: Rounds):
    from . import sites

    return sites.bake_off(find(body), body.rounds, body.floor, body.home_loss)


@app.post("/api/ship")
def ship(body: Ship):
    from . import sites

    site = find(body)
    tried = sites.bake_off(site, body.rounds, body.floor, body.home_loss)
    if body.repair:
        chosen = next(r for r in tried["repairs"] if r["repair"] == body.repair)
        if chosen["status"] == "impossible":
            raise HTTPException(409, chosen["why"])
        if chosen["status"] != "pass" and len(body.reason.strip()) < 5:
            raise HTTPException(409, f"The gate is closed. {chosen['why']} To ship anyway, write a reason.")
    result = sites.next_batch(site, body.repair, body.rounds, body.floor)
    override = bool(body.repair) and chosen["status"] != "pass"
    return {**result, "override": override, "reason": body.reason.strip() if override else ""}


@app.post("/api/note")
def write_note(body: Rounds, x_visitor_id: str = Header("", max_length=64)):
    from . import note, sites

    site = find(body)
    tried = sites.bake_off(site, body.rounds, body.floor, body.home_loss)
    visitor = re.sub(r"[^A-Za-z0-9-]", "", x_visitor_id)
    return note.write(note.facts(site.name, body.floor, tried), visitor)


@app.post("/api/tables")
def tables(body: Tables):
    from . import table

    try:
        return table.run(body.home_csv, body.field_csv, body.floor, body.home_loss)
    except table.TableError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/sample-tables")
def sample_tables():
    from . import table

    return table.sample()


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
