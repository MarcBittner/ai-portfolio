import os
import re
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from .case import write_case
from .replay import EARLIEST, LATEST, Plan, advise, price_of_rules, summarise
from .tables import COLUMNS, TableError, load, sample_tables

MAX_BODY = 300_000
slots = threading.BoundedSemaphore(2)
app = FastAPI(title="Blocked hours coverage desk")


class PlanIn(BaseModel):
    starts: dict[str, str] = Field(default_factory=dict, max_length=12)
    desk: bool = False
    hire: bool = False
    after: Literal["none", "team", "vendor"] = "none"
    page_people: int = Field(5, ge=1, le=100_000)
    vendor_donor: bool = False
    approval: Literal["all", "donor"] = "all"
    reply_hours: float = Field(8, ge=0.5, le=80)
    goal: float = Field(40, ge=0, le=5000)
    budget: float = Field(60_000, ge=0, le=100_000_000)

    @field_validator("starts")
    @classmethod
    def whole_hours(cls, starts):
        for at in starts.values():
            if not re.fullmatch(r"\d\d:00", at) or not EARLIEST <= int(at[:2]) <= LATEST:
                raise ValueError(f"a start must be a full hour from {EARLIEST:02}:00 to {LATEST}:00")
        return starts


class Ask(BaseModel):
    tables: dict[str, str] | None = None
    plan: PlanIn = Field(default_factory=PlanIn)


class BodyLimit:
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.inner(scope, receive, send)
        body, more = b"", True
        while more:
            part = await receive()
            if part["type"] == "http.disconnect":
                return
            body += part.get("body", b"")
            more = part.get("more_body", False)
            if len(body) > MAX_BODY:
                answer = JSONResponse({"message": "Your tables are too large. Together they may hold 300 KB."}, 413)
                return await answer(scope, receive, send)
        parts = iter([{"type": "http.request", "body": body, "more_body": False}])

        async def again():
            return next(parts, None) or await receive()

        await self.inner(scope, again, send)


app.add_middleware(BodyLimit)


@app.exception_handler(TableError)
def table_error(_: Request, e: TableError):
    return JSONResponse({"table": e.table, "line": e.line, "message": e.message}, 422)


@app.exception_handler(RequestValidationError)
def bad_request(_: Request, e: RequestValidationError):
    return JSONResponse({"message": f"The request could not be read: {e.errors()[0]['msg'][:200]}."}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return sample_tables()


@app.post("/api/review")
def review(ask: Ask):
    if ask.tables is not None and (missing := sorted(set(COLUMNS) - set(ask.tables))):
        raise TableError(missing[0], 1, f"The table {missing[0]} is missing.")
    data = load(ask.tables or sample_tables())
    plan = Plan(**ask.plan.model_dump())
    if unknown := sorted(set(plan.starts) - {p.name for p in data.team}):
        raise TableError("team", 1, f'"{unknown[0][:40]}" is not in the team table.')
    with slots:
        summary, rules = summarise(data, plan), price_of_rules(data, plan)
        steps = advise(data, plan)
    team = [{"name": p.name, "zone": p.zone, "start": plan.starts.get(p.name) or f"{p.start:%H:%M}",
             "usual": f"{p.start:%H:%M}", "onCall": p.on_call, "donor": p.donor} for p in data.team]
    return summary | {"rules": rules, "steps": steps, "team": team, "costs": data.costs,
                      "case": write_case(data, plan, summary, rules)}


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/")
    def page():
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/{path:path}")
def elsewhere(path: str):
    if path.startswith(("api/", "assets/")) or not path:
        return JSONResponse({"message": "There is nothing at this address."}, 404)
    return RedirectResponse("/")
