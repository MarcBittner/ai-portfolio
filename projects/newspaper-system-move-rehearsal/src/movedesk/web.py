"""The public page and its four calls. The browser keeps which systems have moved; a move keeps nothing after it."""

import asyncio
import contextlib
import logging
import secrets
from pathlib import Path

from aiohttp import web

from .estate import SYSTEMS, costs
from .move import Move
from .plan import check_moved, group_of, order

log = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"
AT_ONCE = 4
TIME_LIMIT = 60
MOVES = web.AppKey("moves", dict)
TASKS = web.AppKey("tasks", dict)
PACE = web.AppKey("pace", float)


def refuse(status: int, message: str) -> web.Response:
    return web.json_response({"error": message}, status=status)


async def health(request):
    return web.json_response({"ok": True})


async def index(request):
    return web.FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


async def state(request):
    moved = {s for s in request.query.get("moved", "").split(",") if s}
    try:
        check_moved(moved)
    except ValueError as problem:
        return refuse(422, str(problem))
    systems = [
        {"id": key, "name": s.name, "does": s.does, "moved": key in moved, "group": list(group_of(key))}
        for key, s in SYSTEMS.items()
    ]
    return web.json_response({"systems": systems, "steps": order(moved), "costs": costs()})


async def start(request):
    try:
        body = await request.json()
        moved, systems = set(body["moved"]), list(body["systems"])
        check_moved(moved)
        wanted = set(systems)
        whole_group = bool(systems) and wanted <= set(SYSTEMS) and wanted == set(group_of(systems[0]))
        if not (whole_group or (len(systems) == 1 and systems[0] in SYSTEMS)) or wanted & moved:
            raise ValueError("Choose one system, or systems that move together, that have not moved yet.")
    except (KeyError, TypeError):
        return refuse(422, "Send which systems have moved and which to move.")
    except ValueError as problem:
        return refuse(422, str(problem))
    moves, tasks = request.app[MOVES], request.app[TASKS]
    if sum(not t.done() for t in tasks.values()) >= AT_ONCE:
        return refuse(429, "Four moves are running for other visitors. Try again in a few seconds.")
    key = secrets.token_urlsafe(12)
    move = Move(moved, [s for s in SYSTEMS if s in wanted], phase_seconds=request.app[PACE])
    moves[key] = move
    tasks[key] = asyncio.create_task(perform(request.app, key, move))
    return web.json_response({"id": key}, status=201)


async def perform(app, key, move):
    try:
        async with asyncio.timeout(TIME_LIMIT), move:
            await move.run()
            move.lost = await move.lost_subscribers()
    except Exception:
        log.exception("a move stopped")
        move.outcome = "stopped"
    finally:
        asyncio.get_running_loop().call_later(TIME_LIMIT, forget, app, key)


def forget(app, key):
    app[MOVES].pop(key, None)
    app[TASKS].pop(key, None)


def found(request) -> Move | None:
    return request.app[MOVES].get(request.match_info["move"])


async def progress(request):
    move = found(request)
    if not move:
        return refuse(404, "That move is over and forgotten.")
    snapshot = move.snapshot()
    # The outcome is only final once the subscribers have been checked.
    if move.outcome in ("moved", "went back") and move.lost is None:
        snapshot["outcome"] = "running"
    return web.json_response(snapshot)


async def break_new(request):
    move = found(request)
    if not move or move.outcome != "running" or not hasattr(move, "sides"):
        return refuse(409, "No move is running.")
    move.break_new()
    return web.json_response({"ok": True})


async def stop(request):
    task = request.app[TASKS].get(request.match_info["move"])
    if task:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
    forget(request.app, request.match_info["move"])
    return web.json_response({"ok": True})


async def close(app):
    for task in app[TASKS].values():
        task.cancel()
    await asyncio.gather(*app[TASKS].values(), return_exceptions=True)


def create_app(pace: float = 2.0) -> web.Application:
    app = web.Application(client_max_size=2048)
    app[MOVES], app[TASKS], app[PACE] = {}, {}, pace
    app.router.add_get("/", index)
    app.router.add_get("/health", health)
    app.router.add_get("/api/state", state)
    app.router.add_post("/api/moves", start)
    app.router.add_get("/api/moves/{move}", progress)
    app.router.add_post("/api/moves/{move}/break", break_new)
    app.router.add_post("/api/moves/{move}/stop", stop)
    app.router.add_static("/static", STATIC)
    app.on_cleanup.append(close)
    return app
