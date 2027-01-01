import json
import os
import secrets
from collections import OrderedDict
from pathlib import Path

from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from .agents import ask_both, new_visitor
from .store import AGENTS, FIELDS, MONTHS, REASONS, SEED, SOURCES, Refused, Visitor, nice_day, nice_moment

STATIC = Path(__file__).parent / "static"
MAX_VISITORS = 300
MAX_BODY = 2000
HEADERS = {"Cache-Control": "no-store"}

visitors: OrderedDict[str, Visitor] = OrderedDict()


def keep(key: str, visitor: Visitor) -> None:
    visitors[key] = visitor
    visitors.move_to_end(key)
    while len(visitors) > MAX_VISITORS:
        visitors.popitem(last=False)


def describe(visitor: Visitor, p) -> dict:
    blockers = visitor.blockers(p) if p.status == "waiting" else []
    state = "ready" if not blockers else "gone" if blockers[0][0] == "no_longer_holds" else "waits"
    return {
        "id": p.id, "agent": AGENTS[p.agent], "company": p.company, "field": FIELDS[p.field], "key": p.field,
        "before": p.before, "after": p.after, "title": p.title(), "why": p.why,
        "source": SOURCES[p.source], "source_text": SEED["sources"][p.source],
        "state": state, "blockers": [text for _, text in blockers],
    }


async def state(visitor: Visitor) -> dict:
    with visitor.lock:
        last = visitor.find(visitor.last) if visitor.last else None
    seen = await ask_both(visitor, last.company if last else None)
    with visitor.lock:
        paid = visitor.paid
        log = []
        for line in visitor.log:
            p = visitor.find(line["proposal"]) if line["proposal"] else None
            in_force = bool(p) and line["kind"] == "yes" and p.status == "yes"
            log.append({
                **line, "undo": in_force, "title": p.title() if p else None,
                "broken": visitor.broken_reasons(p) if in_force else [],
            })
        result = None
        if last:
            result = {
                "company": last.company, "field": FIELDS[last.field], "now": visitor.records[last.company][last.field],
                "asker": AGENTS[last.agent], "status": last.status, "reason": last.reason,
                "agents": [
                    {"name": AGENTS[a], "reads": s["record"][last.field] if s["record"] else None, "told": s["told"]}
                    for a, s in seen.items()
                ],
            }
        return {
            "version": visitor.version,
            "today": nice_day(SEED["today"]),
            "waiting": [describe(visitor, p) for p in visitor.proposals if p.status == "waiting"],
            "log": log,
            "result": result,
            "payments": {
                "imported": visitor.imported,
                "last_ran": nice_moment(SEED["import_runs_at"] if visitor.imported else SEED["payments_last_ran"]),
                "missed_nights": visitor.missed_nights(),
            },
            "definition": {
                "months": visitor.months(), "options": MONTHS, "meaning": visitor.meaning(),
                "file": json.dumps(visitor.definition, indent=2),
                "answers": [{"name": AGENTS[a], **s["count"]} for a, s in seen.items()],
            },
            "reasons": REASONS,
            "companies": [
                {
                    "name": name, **values, "customer": visitor.is_customer(name),
                    "last_paid": nice_day(paid[name]) if paid[name] else "never",
                }
                for name, values in visitor.records.items()
            ],
        }


def reply(request, body: dict, key: str, status: int = 200) -> JSONResponse:
    response = JSONResponse(body, status_code=status, headers=HEADERS)
    if request.cookies.get("sid") != key:
        response.set_cookie("sid", key, httponly=True, samesite="lax")
    return response


async def current(request) -> tuple[str, Visitor, bool]:
    key = request.cookies.get("sid", "")
    visitor = visitors.get(key)
    known = visitor is not None
    if not known:
        key, visitor = secrets.token_urlsafe(18), await new_visitor()
    keep(key, visitor)
    return key, visitor, known


async def get_state(request):
    key, visitor, _ = await current(request)
    return reply(request, {"state": await state(visitor)}, key)


async def body_of(request) -> dict:
    # A JSON content type cannot be sent cross-site without a preflight, which this app never grants.
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise ValueError
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY:
            raise ValueError
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise TypeError
    return data


def need(data: dict, name: str, kind: type):
    value = data.get(name)
    if type(value) is not kind:
        raise TypeError
    return value


def action(run):
    async def endpoint(request):
        try:
            data = await body_of(request)
        except (ValueError, TypeError):
            return JSONResponse({"error": "The request was not understood."}, status_code=422)
        key, visitor, known = await current(request)
        error, status, extra = None, 200, {}
        try:
            if not known:
                raise Refused("The sample data started again, so nothing was done. Here it is as on a first visit.")
            extra = run(visitor, data) or {}
        except Refused as stop:
            error, status = str(stop), 409
        except (ValueError, TypeError):
            error, status = "The request was not understood.", 422
        return reply(request, {"state": await state(visitor), "error": error, **extra}, key, status)

    return endpoint


def approve(visitor, data):
    visitor.approve(need(data, "id", str))


def refuse(visitor, data):
    visitor.refuse(need(data, "id", str), need(data, "reason", str))


def preview(visitor, data):
    return {"preview": visitor.undo_preview(need(data, "id", str))}


def undo(visitor, data):
    also = need(data, "also", list)
    if not all(isinstance(one, str) for one in also):
        raise TypeError
    visitor.undo(need(data, "id", str), also, need(data, "version", int))


def definition(visitor, data):
    visitor.set_months(need(data, "months", int))


def payments(visitor, data):
    visitor.run_import()


async def reset(request):
    key = request.cookies.get("sid", "")
    if key not in visitors:
        key = secrets.token_urlsafe(18)
    visitor = await new_visitor()
    keep(key, visitor)
    return reply(request, {"state": await state(visitor), "error": None}, key)


async def health(request):
    return JSONResponse({"ok": True})


async def index(request):
    return FileResponse(STATIC / "index.html")


app = Starlette(
    routes=[
        Route("/", index),
        Route("/health", health),
        Route("/api/state", get_state),
        Route("/api/approve", action(approve), methods=["POST"]),
        Route("/api/refuse", action(refuse), methods=["POST"]),
        Route("/api/undo/preview", action(preview), methods=["POST"]),
        Route("/api/undo", action(undo), methods=["POST"]),
        Route("/api/definition", action(definition), methods=["POST"]),
        Route("/api/import", action(payments), methods=["POST"]),
        Route("/api/reset", reset, methods=["POST"]),
        Mount("/static", StaticFiles(directory=STATIC)),
    ]
)


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), log_level="warning")
