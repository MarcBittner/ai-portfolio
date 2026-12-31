import os
import secrets
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from restoreproof import sample as samples

STATIC = Path(__file__).parent / "static"
COOKIE = "restore_visit"
MAX_VISITORS = 500
# A restore holds the whole database in memory, so only a few run at once.
RESTORES = threading.Semaphore(3)


class Pick(BaseModel):
    system: str = Field(max_length=40)


def _when(moment: datetime) -> str:
    return f"{moment.day} {moment:%b %H:%M}"


def _describe(sample: samples.Sample, system: samples.System, visit: dict) -> dict:
    result = visit.get("result")
    older = visit.get("older")
    if older:
        status = "older"
        proven = (
            f"Today: the backup of {older['taken']}. {older['hours_lost']} hours of data lost "
            f"(promise: {system.promise_hours})."
        )
    elif result and result["proven"]:
        status, proven = "proven", "Today: last night\u2019s backup."
    else:
        status = "failed" if result else "unchecked"
        days = system.last_proven_days_ago
        before = "Never" if days is None else f"{days} days ago"
        proven = f"Failed today. Before that: {before.lower()}." if result else before
    return {
        "id": system.id,
        "name": system.name,
        "owner": system.owner,
        "promise_hours": system.promise_hours,
        "last_backup": _when(sample.taken_at(0)),
        "size_kb": round(sample.size(system.id, 0) / 1024),
        "last_proven": proven,
        "status": status,
        "result": result,
        "older": older,
    }


def _state(sample: samples.Sample, visits: dict) -> dict:
    systems = [_describe(sample, s, visits.get(s.id, {})) for s in samples.SYSTEMS]
    counts = {k: sum(s["status"] == k for s in systems) for k in ("proven", "older", "failed", "unchecked")}
    failed = counts["failed"] + counts["older"]
    back = f" ({counts['older']} of them restored from an older one)" if counts["older"] else ""
    line = (
        f"{_when(sample.now)} UTC: {counts['proven']} of {len(systems)} systems proven from last "
        f"night\u2019s backup, {failed} failed it{back}, {counts['unchecked']} not yet checked in this visit."
    )
    return {
        "as_of": _when(sample.now),
        "systems": systems,
        "counts": counts,
        "evidence_line": line,
        "faults": list(samples.FAULTS.values()),
    }


def create_app() -> FastAPI:
    lock = threading.Lock()
    visitors: OrderedDict[str, dict] = OrderedDict()
    current: dict = {}

    def build() -> samples.Sample:
        now = datetime.now(UTC).replace(tzinfo=None, minute=0, second=0, microsecond=0)
        return samples.Sample(now)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        current["sample"] = build()
        yield

    app = FastAPI(title="Restore proof desk", lifespan=lifespan, docs_url=None, redoc_url=None,
                  openapi_url=None)

    def sample() -> samples.Sample:
        # "Last night" has to stay last night in a container that runs for weeks.
        with lock:
            if datetime.now(UTC).replace(tzinfo=None) - current["sample"].now > timedelta(hours=25):
                current["sample"] = build()
                visitors.clear()
            return current["sample"]

    def visit_of(request: Request) -> dict:
        with lock:
            return dict(visitors.get(request.cookies.get(COOKIE, ""), {}))

    def remember(request: Request, response: Response, system_id: str, entry: dict) -> dict:
        with lock:
            key = request.cookies.get(COOKIE, "")
            if key not in visitors:
                key = secrets.token_urlsafe(16)
                response.set_cookie(COOKIE, key, httponly=True, samesite="lax", max_age=86400)
            visits = visitors.setdefault(key, {})
            visits[system_id] = entry
            visitors.move_to_end(key)
            while len(visitors) > MAX_VISITORS:
                visitors.popitem(last=False)
            return dict(visits)

    def find(system_id: str) -> samples.System:
        for system in samples.SYSTEMS:
            if system.id == system_id:
                return system
        raise HTTPException(404, "There is no such system in the sample.")

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/api/state")
    def state(request: Request):
        return _state(sample(), visit_of(request))

    @app.post("/api/check")
    def check(pick: Pick, request: Request, response: Response):
        system, data = find(pick.system), sample()
        with RESTORES:
            result = data.check(system, 0)
        return _state(data, remember(request, response, system.id, {"result": result}))

    @app.post("/api/older")
    def older(pick: Pick, request: Request, response: Response):
        system, data = find(pick.system), sample()
        entry = visit_of(request).get(system.id)
        if not entry or entry["result"]["proven"]:
            raise HTTPException(409, "Check last night\u2019s backup first. This is for one that failed.")
        tried = []
        for night in range(1, samples.NIGHTS):
            with RESTORES:
                result = data.check(system, night)
            tried.append({"taken": _when(data.taken_at(night)), "good": result["readable"]})
            if result["readable"]:
                entry = {
                    "result": entry["result"],
                    "older": {
                        "taken": _when(data.taken_at(night)),
                        "tried": tried,
                        "hours_lost": result["age_hours"],
                        "records_lost": data.live_rows[system.id] - result["rows"],
                        "within_promise": result["age_hours"] <= system.promise_hours,
                        "steps": result["steps"],
                        "seconds": result["seconds"],
                    },
                }
                return _state(data, remember(request, response, system.id, entry))
        raise HTTPException(409, "No older backup in the sample restores cleanly.")

    @app.post("/api/reset")
    def reset(request: Request, response: Response):
        with lock:
            visitors.pop(request.cookies.get(COOKIE, ""), None)
        response.delete_cookie(COOKIE)
        return _state(sample(), {})

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


def port() -> int:
    return int(os.environ.get("PORT", "8080"))
