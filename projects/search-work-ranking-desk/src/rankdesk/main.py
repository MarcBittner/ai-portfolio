import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import plan, ticket
from .export import ExportError
from .models import Workspace

HERE = Path(__file__).parent
WEB = Path(os.environ.get("WEB_DIST", HERE.parents[1] / "web" / "dist"))
MAX_BODY = 3_000_000

app = FastAPI(title="Search work ranking desk")


class TicketRequest(BaseModel):
    workspace: Workspace
    id: str = Field(max_length=12)


FIELDS = {"pages": "pages", "queries": "searches", "searches": "searches a month", "places": "places to move up", "dev": "development hours",
          "content": "content hours", "claims": "claims review hours", "wording": "wording", "asked_by": "asked by",
          "asked_clicks": "clicks promised", "title": "title", "brand_terms": "branded terms", "hosts": "sites",
          "visit_value": "value of a visit", "citation_value": "value of AI answer views", "hour_cost": "cost of an hour",
          "small_value": "batch limit", "export": "search export", "requests": "requests", "results": "results", "needs": "work that comes first",
          "expected": "calculated gain", **{f"{a}_{b}": f"weeks {b}" for a in ("changed", "untouched", "brand") for b in ("before", "after")}}


def plain_error(error: dict, body: object) -> str:
    """The first thing wrong with what was sent, in the words of the screen."""
    path = [p for p in error["loc"] if p not in ("body", "workspace")]
    kind, limit = error["type"], error.get("ctx", {})
    if kind == "value_error":
        return error["msg"].removeprefix("Value error, ")
    owner = ""
    if len(path) > 1 and path[0] in ("requests", "results") and isinstance(path[1], int):
        try:
            source = body.get("workspace", body)
            owner = str(source[path[0]][path[1]]["id"])[:12]
        except (AttributeError, LookupError, TypeError):
            owner = f"{path[0]} {path[1] + 1}"
        path = path[2:]
    name = next((FIELDS[p] for p in reversed(path) if p in FIELDS), "")
    where = ", ".join(x for x in (owner, name) if x)
    where = where[:1].upper() + where[1:] if where else "The list"
    what = {"string_too_long": "longer than {max_length} characters", "too_long": "more than {max_length} entries",
            "greater_than_equal": "must be {ge} or more", "less_than_equal": "must be {le} or less", "string_too_short": "must not be empty",
            "missing": "is missing"}.get(kind)
    if what is None:
        what = "must be a number" if kind.startswith(("float", "finite")) else "cannot be read"
    return f"{where}: {what.format(**{k: f'{v:g}' if isinstance(v, float) else v for k, v in limit.items()})}."


@app.middleware("http")
async def limit_body(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY or "transfer-encoding" in request.headers):
        return JSONResponse({"detail": "That is more than 3 MB. Keep only the pages on the list."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def explain(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": plain_error(exc.errors()[0], exc.body)}, 422)


@app.exception_handler(ExportError)
async def bad_export(_: Request, exc: ExportError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {**json.loads((HERE / "sample.json").read_text("utf-8")), "export": (HERE / "sample.csv").read_text("utf-8")}


@app.post("/api/plan")
def make_plan(ws: Workspace) -> dict:
    return plan.build(ws)


@app.post("/api/ticket")
def make_ticket(body: TicketRequest) -> dict:
    out = plan.build(body.workspace)
    item = next((i for i in out["items"] if body.id in (i["id"], *i["members"])), None)
    if not item:
        raise HTTPException(404, "No such request on the list")
    if item["status"] != "do":
        raise HTTPException(409, "Only work that is in this month gets a ticket")
    requests = [r.model_dump() for r in body.workspace.requests if r.id in item["members"]]
    facts = [out["facts"][r["id"]] for r in requests]
    if len(requests) > 1:
        return ticket.write(*ticket.together(item["title"], requests, facts), item)
    return ticket.write(requests[0], facts[0], item)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
