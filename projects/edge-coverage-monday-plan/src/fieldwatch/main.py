from __future__ import annotations

import asyncio
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .faults import find_faults
from .log import Log, ReaderError, read_log, watching
from .notes import customer_notes, team_note, week_time
from .plan import MAX_FAULTS, Engineer, Plan, Planned, best_plan, compare, ticket_order
from .sample import PLANNED, TEAM, sample_log

MAX_LOG = 10_000_000
MAX_BODY = 12_500_000  # the same log with its quotes escaped, and the team
LARGE = 1_000_000
one_large_log = asyncio.Semaphore(1)  # two or more at once can need more memory than the server has
app = FastAPI(title="Edge Coverage Monday Plan")


class EngineerIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    place: Literal["EU", "US"]
    skills: list[Literal["edge", "cloud", "network"]]
    days: float = Field(ge=0, le=5)


class PlannedIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    owner: str = Field(max_length=40)
    days: float = Field(gt=0, le=5)
    fixed: bool


class WeekIn(BaseModel):
    log: str | None = Field(default=None, max_length=MAX_LOG)
    team: list[EngineerIn] = Field(max_length=8)
    planned: list[PlannedIn] = Field(max_length=20)
    target: float = Field(default=93, ge=50, le=100)
    first: Literal["promises", "hours"] = "promises"


@app.middleware("http")
async def limit_body(request: Request, call_next):
    size = request.headers.get("content-length", "0" if request.method != "POST" else "")
    if not size.isdigit():
        return JSONResponse({"message": "The request does not say how long it is."}, 411)
    if int(size) > MAX_BODY:
        return JSONResponse({"message": "The log is larger than 10 MB. Send the last week only."}, 413)
    if int(size) <= LARGE:
        return await call_next(request)
    try:
        await asyncio.wait_for(one_large_log.acquire(), 60)
    except TimeoutError:
        return JSONResponse({"message": "The server is busy with other large logs. Try again in a minute."}, 429)
    try:
        await asyncio.wait_for(request.body(), 45)
        return await call_next(request)
    except TimeoutError:
        return JSONResponse({"message": "The log took too long to arrive. Try again, or send fewer lines."}, 408)
    finally:
        one_large_log.release()


@app.exception_handler(ReaderError)
async def reader_error(_: Request, e: ReaderError) -> JSONResponse:
    return JSONResponse({"message": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def shape_error(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    where = " ".join(str(x + 1) if isinstance(x, int) else str(x) for x in first["loc"][1:])
    return JSONResponse({"message": f"{where or 'Request'}: {first['msg']}."}, 422)


@lru_cache(maxsize=1)
def sample_text() -> str:
    return sample_log()


@lru_cache(maxsize=1)
def parsed_sample() -> Log:
    return read_log(sample_text())


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/sample")
def sample() -> dict:
    return {"team": TEAM, "planned": PLANNED, "target": 93, "first": "promises"}


@app.get("/api/sample-log")
def download_sample() -> Response:
    return Response(sample_text(), media_type="application/x-ndjson", headers={
        "Cache-Control": "private, no-store", "Content-Disposition": 'attachment; filename="edge-agent-week.jsonl"'})


@app.post("/api/week")
def week(body: WeekIn) -> dict:
    log = parsed_sample() if body.log is None else read_log(body.log)
    names = [e.name for e in body.team]
    if len(set(names)) < len(names):
        raise ReaderError("Two people on the team have the same name.")
    if len({p.name for p in body.planned}) < len(body.planned):
        raise ReaderError("Two pieces of planned work have the same name.")
    team = [Engineer(e.name, e.place, set(e.skills), e.days) for e in body.team]
    planned = [Planned(p.name, p.owner, p.days, p.fixed) for p in body.planned]
    faults = find_faults(log)
    best = best_plan(log, faults, team, planned, body.target, body.first)
    tickets = ticket_order(log, faults, team, planned, body.target)
    now = max(s.last.hour for s in log.sites.values())

    def show(plan: Plan) -> dict:
        return {
            "lost": plan.lost, "broken": plan.broken, "stopped": plan.stopped, "left": plan.left, "at_risk": plan.at_risk, "proven": plan.proven,
            "work": {n: [{"fault": w.fault, "first": w.first, "days": w.days, "back": week_time(w.back), "wait": w.back < 168} for w in work]
                     for n, work in plan.work.items()},
            "customers": {n: vars(c) for n, c in plan.customers.items()},
        }

    by_site: dict[str, list[str]] = {}
    for f in faults:
        for s in f.sites:
            by_site.setdefault(s, []).append(f.id)
    sites = []
    for s in log.sites.values():
        up = s.last.hour == now
        sites.append({"name": s.name, "customer": s.customer, "region": s.region, "cams": s.cams, "agent": s.last.agent, "up": up,
                      "now": watching(s.last) if up else 0.0, "week": 100 * s.watched, "faults": by_site.get(s.name, []),
                      "last": {**s.last.values, "agent": s.last.agent, "silent_hours": now - s.last.hour}})
    return {
        "from": log.start.isoformat(), "to": log.end.isoformat(), "lines": log.lines, "sites": sites, "max_faults": MAX_FAULTS,
        "faults": [{
            "id": f.id, "kind": f.kind, "title": f.title, "fix": f.fix, "skill": f.skill, "days": f.days, "wait": f.wait, "needs_eu": f.needs_eu,
            "cams": sum(log.sites[s].cams for s in f.sites),
            "daily": sum(log.sites[s].cams * h.lost * 24 for s, h in f.sites.items()),
            "starts": min(h.starts for h in f.sites.values()), "starts_at": week_time(min(h.starts for h in f.sites.values())),
            "since_hours": now - f.since,
            "sites": {s: {"evidence": h.evidence, "lost": h.lost, "starts": h.starts} for s, h in f.sites.items()},
        } for f in faults],
        "best": show(best), "tickets": show(tickets),
        "why": [r | {"back": week_time(r["back"]), "instead": week_time(r["instead"])} for r in compare(log, faults, best, tickets)],
        "team_note": team_note(best, faults), "customer_notes": customer_notes(log, best, faults, body.target),
    }


web = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if web.is_dir():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
