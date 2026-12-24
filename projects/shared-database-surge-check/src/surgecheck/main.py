from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import artefacts, changes, rehearsal
from .budget import BUSY_TARGET, Load, check

STATIC = Path(__file__).parent / "static"
MOST_BYTES = 200_000
MOST_WAITING = 4
SAMPLE_REQUEST = {
    "site": "northbay-hospitals", "max_replicas": 12, "learners": 6000, "seconds_between_pages": 30, "page_ms": 600,
    "database_ms": 180,
}  # fmt: skip

log = logging.getLogger("surgecheck")
app = FastAPI(title="Shared database surge check")
turn = asyncio.Lock()
waiting = 0

FileText = Annotated[str, Field(max_length=MOST_BYTES)]


class FileSet(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sites: FileText
    database: FileText
    pgbouncer: FileText = ""
    config: FileText = ""


class LoadIn(BaseModel):
    learners: int = Field(ge=1, le=1_000_000)
    seconds_between_pages: float = Field(ge=1, le=3600)
    page_ms: float = Field(ge=10, le=60_000)
    database_ms: float = Field(ge=1, le=60_000)

    @model_validator(mode="after")
    def database_is_part_of_the_page(self):
        if self.database_ms > self.page_ms:
            raise ValueError("Database time is part of the page time, so it cannot be longer.")
        return self

    def load(self) -> Load:
        return Load(self.learners, self.seconds_between_pages, self.page_ms, self.database_ms)


class CheckIn(LoadIn):
    files: FileSet
    original: FileSet | None = None
    site: str = Field(max_length=300)
    max_replicas: int = Field(ge=1, le=2000)


class ApplyIn(CheckIn):
    option: Literal["cap", "pool", "raise", "site_settings"]


@app.exception_handler(artefacts.InputError)
async def unreadable(_: Request, exc: artefacts.InputError):
    return JSONResponse({"detail": str(exc)}, 422)


LABELS = {
    "learners": "Learners online", "seconds_between_pages": "Seconds between pages", "page_ms": "Page time",
    "database_ms": "Database time", "max_replicas": "maxReplicas", "site": "Site", "sites": "sites.yaml",
    "database": "database.tf", "pgbouncer": "pgbouncer.ini", "config": "config.php",
}  # fmt: skip


@app.exception_handler(RequestValidationError)
async def out_of_range(_: Request, exc: RequestValidationError):
    err = exc.errors()[0]
    name = LABELS.get(str(err["loc"][-1]), "The request")
    if err["type"] == "string_too_long":
        text = f"{name} is longer than {MOST_BYTES // 1000} kB."
    elif err["type"] == "value_error":
        text = str(err["ctx"]["error"])
    else:
        text = f"{name}: {err['msg'].lower().replace('input', 'it')}."
    return JSONResponse({"detail": text}, 422)


@app.exception_handler(Exception)
async def unexpected(_: Request, exc: Exception):
    log.exception("unexpected", exc_info=exc)
    return JSONResponse({"detail": "This input could not be checked. Nothing was changed."}, 500)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {"files": changes.sample(), "request": SAMPLE_REQUEST}


@app.post("/api/sites")
def sites(files: FileSet):
    found, _ = artefacts.read_sites(files.sites)
    return {"sites": [{"name": s.name, "pods_max": s.pods_max} for s in found]}


def wanted_files(body: CheckIn) -> dict[str, str]:
    return changes.set_max_replicas(body.files.model_dump(), body.site, body.max_replicas)


def view(body: CheckIn, files: dict[str, str]) -> dict:
    load = body.load()
    r = check(files, body.site, load)
    original = body.original.model_dump() if body.original else files
    try:
        before = changes.site_of(original, body.site).pods_max
    except artefacts.InputError:
        before = None
    found = changes.options(files, body.site, load)
    best = changes.recommend(found)
    codes = {f.code for f in r.findings if f.blocks}
    mine = r.site
    return {
        "verdict": r.verdict,
        "server": {
            "name": r.server.identifier, "class": r.server.instance_class, "max_connections": r.max_connections,
            "reserved": r.server.reserved, "usable": r.usable,
        },
        "site": {
            "name": mine.name, "pods_before": before, "pods_max": mine.pods_max, "pods_at_peak": r.pods_at_peak,
            "workers": mine.workers, "cron": mine.cron, "ceiling": r.site_ceiling, "clients": r.site_clients,
            "pool": {"size": r.pool.size, "pods": r.pooler_pods, "mode": r.pool.mode} if r.pool else None,
            "surge": mine.surge,
        },
        "neighbours": [{"site": n.site, "connections": n.connections, "how": n.how} for n in r.neighbours],
        "neighbours_smallest": r.neighbours_smallest,
        "total": r.total,
        "first_refused_pod": r.first_refused_pod,
        "load": {
            "pages_per_second": round(load.pages_per_second, 1), "workers_needed": r.workers_needed,
            "pods_needed": r.pods_needed, "carried": r.learners_carried, "busy_target": BUSY_TARGET,
            "busy_workers": round(load.pages_per_second * load.page_ms / 1000, 1),
        },
        "findings": [vars(f) for f in r.findings],
        "options": [vars(o) for o in found],
        "recommended": best.id if best and r.verdict == "hold" else None,
        "site_fix": bool(codes & {"task_lock", "cursors", "login_sessions"}),
        "files": files,
        "diff": changes.diff(original, files),
    }  # fmt: skip


@app.post("/api/check")
def run_check(body: CheckIn):
    return view(body, wanted_files(body))


@app.post("/api/apply")
def run_apply(body: ApplyIn):
    files = changes.apply(wanted_files(body), body.option, body.site, body.load())
    body.max_replicas = changes.site_of(files, body.site).pods_max
    return view(body, files)


@app.post("/api/rehearse")
async def run_rehearsal(body: CheckIn):
    global waiting
    result = await asyncio.to_thread(lambda: check(wanted_files(body), body.site, body.load()))
    if waiting >= MOST_WAITING:
        raise HTTPException(409, "Other visitors are rehearsing. Press the button again in half a minute.")
    waiting += 1
    try:
        async with turn:
            return await asyncio.wait_for(rehearsal.run(result, body.page_ms, body.database_ms), 30)
    except (TimeoutError, OSError, RuntimeError, rehearsal.psycopg.Error) as exc:
        log.warning("rehearsal failed: %s", re.sub(r"\s+", " ", str(exc)))
        raise HTTPException(424, "The rehearsal database did not start. The check above still holds.") from exc
    finally:
        waiting -= 1


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/{name}")
def asset(name: str):
    if name not in ("app.js", "style.css", "icon.svg"):
        raise HTTPException(404, "There is no such page.")
    return FileResponse(STATIC / name, headers={"Cache-Control": "no-cache"})
