from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, data, rules

WEB = Path(__file__).parent / "web"
app = FastAPI(title="AI Factory Pursuit Desk", version="0.1.0")
store = {a["id"]: a for a in data.accounts()}


class Evidence(BaseModel):
    element: str
    note: str = Field(max_length=200)


class Terms(BaseModel):
    modules: int = Field(ge=1, le=20)
    discount: float = Field(ge=0, le=30)


class BriefRequest(BaseModel):
    persona: Literal["finance", "operations", "power"]


def account(account_id: str) -> dict:
    if account_id not in store:
        raise HTTPException(404, "No such account")
    return store[account_id]


def territory() -> dict:
    views = [rules.view(a) for a in store.values()]
    return {"accounts": views, "forecast": rules.forecast(views), "plan": rules.PLAN,
            "elements": {k: v[0] for k, v in data.ELEMENTS.items()}}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/territory")
def get_territory() -> dict:
    return territory()


@app.post("/api/accounts/{account_id}/evidence")
def add_evidence(account_id: str, body: Evidence) -> dict:
    a = account(account_id)
    if body.element not in data.ELEMENTS:
        raise HTTPException(404, "No such qualification element")
    note = body.note.strip()
    if len(note.split()) < 3:
        raise HTTPException(422, "Write what the buyer said or did, at least three words")
    a["meddpicc"][body.element] = {"status": "confirmed", "note": note}
    return territory()


@app.post("/api/accounts/{account_id}/terms")
def set_terms(account_id: str, body: Terms) -> dict:
    account(account_id).update(modules=body.modules, discount=body.discount)
    return territory()


@app.post("/api/accounts/{account_id}/brief")
def write_brief(account_id: str, body: BriefRequest, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    view = rules.view(account(account_id))
    if view["deal"]["blocker"]:
        raise HTTPException(409, f"Fix the deal first. {view['deal']['blocker']}")
    return ai.brief(view, body.persona, visitor)


@app.post("/api/reset")
def reset() -> dict:
    store.clear()
    store.update({a["id"]: a for a in data.accounts()})
    return territory()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
