import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .desk import Desk, Refused
from .rule import BY_ID

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
app = FastAPI(title="Bounty bug sibling hunt")
desk = Desk()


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
def state() -> dict:
    return desk.view()


@app.put("/api/rule")
def edit_rule(edit: RuleEdit) -> dict:
    if unknown := set(edit.on) - set(BY_ID):
        raise HTTPException(422, f"Unknown switch: {min(unknown)[:40]}")
    desk.set_rule(frozenset(edit.on))
    return desk.view()


@app.post("/api/widen")
def widen() -> dict:
    desk.widen()
    return desk.view()


@app.post("/api/fix")
def fix_caught() -> dict:
    if not desk.fix_caught():
        raise HTTPException(409, "The rule has caught no open leak, so there is nothing to fix. Widen the rule first.")
    return desk.view()


@app.post("/api/tools/{name}/fix")
def fix_tool(name: str) -> dict:
    if name not in desk.tools:
        raise HTTPException(404, "No such tool")
    desk.fix(name)
    return desk.view()


@app.post("/api/gate")
def gate(wanted: Gate) -> dict:
    desk.set_gate(wanted.on)
    return desk.view()


@app.post("/api/pulls/{number}/safe-read")
def push_safe_read(number: int) -> dict:
    if number not in desk.pulls:
        raise HTTPException(404, "No such pull request")
    desk.push_safe_read(number)
    return desk.view()


@app.post("/api/reset")
def reset() -> dict:
    desk.reset()
    return desk.view()


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
