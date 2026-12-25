import os
from collections import OrderedDict
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .desk import Desk, Refused
from .rule import BY_ID

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_VISITS = 500
app = FastAPI(title="Bounty bug sibling hunt")
visits: OrderedDict[str, Desk] = OrderedDict()
visits_lock = Lock()


def desk_of(request: Request, x_visit: Annotated[str, Header(max_length=64)] = "") -> Desk:
    """Each browser tab works on its own copy. Calls without the header share one."""
    with visits_lock:
        lost = x_visit not in visits
        if lost:
            visits[x_visit] = Desk()
        desk = visits[x_visit]
        visits.move_to_end(x_visit)
        while len(visits) > MAX_VISITS:
            visits.popitem(last=False)
    if lost and x_visit and request.method != "GET" and request.url.path != "/api/reset":
        raise Refused("The server no longer had your copy, so the page is back at the start. Nothing else was changed.")
    return desk


Visit = Annotated[Desk, Depends(desk_of)]


@app.middleware("http")
async def no_shared_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


class RuleEdit(BaseModel):
    on: list[str]


class Gate(BaseModel):
    on: bool


@app.exception_handler(Refused)
def refused(_: Request, e: Refused) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, 409)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/state")
def state(desk: Visit) -> dict:
    return desk.view()


@app.put("/api/rule")
def edit_rule(edit: RuleEdit, desk: Visit) -> dict:
    if unknown := set(edit.on) - set(BY_ID):
        raise HTTPException(422, f"Unknown switch: {min(unknown)[:40]}")
    desk.set_rule(frozenset(edit.on))
    return desk.view()


@app.post("/api/widen")
def widen(desk: Visit) -> dict:
    desk.widen()
    return desk.view()


@app.post("/api/fix")
def fix_caught(desk: Visit) -> dict:
    if not desk.fix_caught():
        raise HTTPException(409, "The rule has caught no open leak, so there is nothing to fix. Widen the rule first.")
    return desk.view()


@app.post("/api/tools/{name}/fix")
def fix_tool(name: str, desk: Visit) -> dict:
    if name not in desk.tools:
        raise HTTPException(404, "No such tool")
    desk.fix(name)
    return desk.view()


@app.post("/api/gate")
def gate(wanted: Gate, desk: Visit) -> dict:
    desk.set_gate(wanted.on)
    return desk.view()


@app.post("/api/pulls/{number}/safe-read")
def push_safe_read(number: int, desk: Visit) -> dict:
    if number not in desk.pulls:
        raise HTTPException(404, "No such pull request")
    desk.push_safe_read(number)
    return desk.view()


@app.post("/api/reset")
def reset(desk: Visit) -> dict:
    desk.reset()
    return desk.view()


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
