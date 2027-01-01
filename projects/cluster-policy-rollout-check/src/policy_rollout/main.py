"""The web server. It keeps nothing: each request carries the visitor's files and decisions, and is then forgotten."""

import asyncio
import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from . import sample
from .release import markdown, release
from .rollout import BadInput, Workspace, check

WEB = Path(__file__).parent / "web"
MAX_BODY = 2_000_000
MAX_WORKSPACES = 12
MAX_JOBS = 300
MAX_ANSWER = 2_000_000
EXAMPLE = "data-prod/river-gauges-prod/cluster-policies"
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}

# Files of a visitor are checked one at a time, so that two large ones cannot use up the memory together.
_turn = asyncio.Semaphore(1)

app = FastAPI(title="Cluster policy rollout check", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.update(HEADERS)
    response.headers.setdefault("Cache-Control", "no-store" if request.url.path.startswith("/api/") else "no-cache")
    return response


def _float(text: str) -> float:
    n = float(text)
    if not math.isfinite(n):
        raise ValueError("number out of range")
    return n


def _no_constant(name: str) -> float:
    raise ValueError(f"{name} is not JSON")


def parse(text: str | bytes, what: str) -> Any:
    try:
        return json.loads(text, parse_float=_float, parse_constant=_no_constant)
    except (ValueError, RecursionError) as e:
        raise BadInput(f"{what} is not valid JSON.") from e


def reply(body: Any, status: int = 200) -> Response:
    # ASCII output, so that a lone surrogate in a visitor's file cannot break the answer
    return Response(json.dumps(body, allow_nan=False), status, media_type="application/json")


async def _body(request: Request) -> Any:
    data = b""
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_BODY:
            raise BadInput("The files are larger than 2 MB together. Use the command line for a large estate.")
    return parse(data, "The request")


def _time(raw: Any) -> datetime:
    if raw in (None, ""):
        raw = sample.inventory()["apply_at"]
    try:
        at = datetime.fromisoformat(str(raw))
        at = at.replace(tzinfo=UTC) if at.tzinfo is None else at.astimezone(UTC)
    except (ValueError, OverflowError) as e:
        raise BadInput("The apply time is not a date and time.") from e
    if not 2000 <= at.year <= 2100:
        raise BadInput("The apply time has to be between the years 2000 and 2100.")
    return at


def _file(raw: Any, what: str) -> Any:
    if isinstance(raw, str):
        if not raw.strip():
            raise BadInput(f"{what} is empty.")
        return parse(raw, what)
    return raw


def jobs_of(raw: Any, what: str = "The job list") -> list[dict]:
    rows = raw.get("jobs") if isinstance(raw, dict) and "jobs" in raw else raw
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list) or not all(isinstance(j, dict) for j in rows):
        raise BadInput(f"{what} has to be the JSON of `databricks jobs list --expand-tasks -o json`.")
    if not all("job_id" in j for j in rows):
        raise BadInput(f"{what} has an entry without a job_id.")
    return rows


def _own(raw: Any) -> list[Workspace]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_WORKSPACES:
        raise BadInput(f"Send between 1 and {MAX_WORKSPACES} workspaces.")
    out = []
    for item in raw:
        if not isinstance(item, dict):
            raise BadInput("A workspace is not complete.")
        unit = str(item.get("unit") or "").strip()[:200]
        if not unit or any(w.unit == unit for w in out):
            raise BadInput("Each workspace needs a folder name of its own.")
        groups = _file(item["groups"], "The group list") if item.get("groups") else {}
        if not isinstance(groups, dict) or not all(isinstance(v, list) for v in groups.values()):
            raise BadInput('The group list has to look like {"group name": ["member", "member"]}.')
        jobs = jobs_of(_file(item.get("jobs"), "The job list"))
        plan = _file(item.get("plan"), "The plan")
        out.append(Workspace(unit, plan, jobs, production=item.get("production") is not False, groups=groups))
    if sum(len(w.jobs) for w in out) > MAX_JOBS:
        raise BadInput(f"The page checks up to {MAX_JOBS} jobs at once. Use the command line for more.")
    return out


def clean_decisions(raw: Any) -> dict:
    """Only the parts the check knows, each with the type it expects."""
    out = {}
    for unit, d in raw.items() if isinstance(raw, dict) else ():
        if not isinstance(d, dict):
            continue
        fixes = {}
        for job_id, f in d["fixes"].items() if isinstance(d.get("fixes"), dict) else ():
            values = f.get("values") if isinstance(f, dict) else None
            if isinstance(values, dict):
                kept = {k: v[:500] if isinstance(v, str) else v for k, v in values.items()
                        if v is None or isinstance(v, str | int | float)}  # fmt: skip
                fixes[job_id] = {"values": kept, "merged": f.get("merged") is True}
        looked = [str(x) for x in d["looked"]] if isinstance(d.get("looked"), list) else []
        out[unit] = {
            "route": d.get("route") if isinstance(d.get("route"), str) else None,
            "looked": looked,
            "moved": d.get("moved") is True,
            "keep_access": d.get("keep_access") is True,
            "fixes": fixes,
        }
    return out


def answer(body: Any) -> dict:
    if not isinstance(body, dict):
        raise BadInput("The request is not complete.")
    at, decisions = _time(body.get("apply_at")), clean_decisions(body.get("decisions"))
    own = body.get("workspaces") is not None
    spaces = _own(body["workspaces"]) if own else sample.workspaces()
    node_types = {} if own else sample.inventory()["node_types"]
    try:
        result = check(spaces, decisions, at, node_types, MAX_ANSWER)
        result["untouched_plan"] = check(spaces, {}, at, node_types, MAX_ANSWER)["summary"]
        steps = release(result["units"], result["errors"])
    except BadInput:
        raise
    except (TypeError, ValueError, KeyError, AttributeError, RecursionError) as e:
        raise BadInput("A part of these files does not have the shape that Terraform or Databricks writes.") from e
    return result | {"own": own, "node_types": node_types, "release": steps, "markdown": markdown(steps)}


@app.exception_handler(BadInput)
async def bad_input(_: Request, e: BadInput) -> JSONResponse:
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(404)
async def nothing_here(request: Request, _: Exception) -> Response:
    if request.url.path.startswith("/api/"):
        return JSONResponse({"error": "There is nothing at this address."}, 404)
    page = (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1"><title>Nothing at this address</title>'
        '<link rel="stylesheet" href="/style.css"><main><p class="wait">There is nothing at this address. '
        '<a href="/">Open the cluster policy rollout check</a></p></main></html>'
    )
    return HTMLResponse(page, 404)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/check")
async def post_check(request: Request) -> Response:
    body = await _body(request)
    if isinstance(body, dict) and body.get("workspaces") is not None:
        async with _turn:
            return reply(await run_in_threadpool(answer, body))
    return reply(await run_in_threadpool(answer, body))


@app.get("/api/example")
def example() -> Response:
    """Real files of one sample workspace, to start from in the form."""
    ws = next(w for w in sample.workspaces() if w.unit == EXAMPLE)
    plan = {k: ws.plan[k] for k in ("format_version", "terraform_version", "resource_changes")}
    return reply({"unit": ws.unit, "plan": plan, "jobs": ws.jobs, "groups": ws.groups})


def _page(name: str, kind: str):
    async def send() -> FileResponse:
        return FileResponse(WEB / name, media_type=kind)

    return send


for _path, _name, _kind in (
    ("/", "index.html", "text/html"),
    ("/app.js", "app.js", "text/javascript"),
    ("/style.css", "style.css", "text/css"),
    ("/icon.svg", "icon.svg", "image/svg+xml"),
):
    app.add_api_route(_path, _page(_name, _kind), methods=["GET", "HEAD"])
