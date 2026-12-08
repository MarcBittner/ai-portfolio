from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import llm, store, suggest
from .data import USERS
from .evaluate import run as run_eval

app = FastAPI(title="rapid-prototype-ai-app-kit", version="0.1.0")
STATIC = Path(__file__).parent / "static"


@app.exception_handler(store.Denied)
async def denied(_: Request, e: store.Denied) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, status_code=e.status)


def visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class Brief(BaseModel):
    text: str


class Decide(BaseModel):
    status: str


class Edit(BaseModel):
    decision: str


class Suggest(BaseModel):
    use_llm: bool = False


class Accept(BaseModel):
    id: int


def ws(sid: str, uid: str, wid: str, write: bool = False):
    return store.workspace(sid, uid, wid, write)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/users")
def users() -> list[dict[str, Any]]:
    return [{"id": k, "name": v["name"], "role": v["role"]} for k, v in USERS.items()]


@app.get("/api/workspaces")
def workspaces(x_session: str = Header(""), x_demo_user: str = Header("dana")) -> list[dict[str, str]]:
    u = store.user(x_demo_user)
    s = store.session(x_session)
    return [{"id": w, "client": s.workspaces[w].client} for w in u["workspaces"]]


@app.get("/api/ws/{wid}")
def get_ws(wid: str, x_session: str = Header(""), x_demo_user: str = Header("dana")) -> dict[str, Any]:
    w, u = ws(x_session, x_demo_user, wid)
    return {**w.view(), "viewer": {"id": u["id"], "name": u["name"], "role": u["role"]}}


@app.put("/api/ws/{wid}/brief")
def put_brief(wid: str, body: Brief, x_session: str = Header(""), x_demo_user: str = Header("dana")):
    w, u = ws(x_session, x_demo_user, wid, True)
    store.set_brief(w, u, body.text)
    return w.view()


@app.post("/api/ws/{wid}/adr/{aid}/decide")
def decide(wid: str, aid: str, body: Decide, x_session: str = Header(""), x_demo_user: str = Header("dana")):
    w, u = ws(x_session, x_demo_user, wid, True)
    store.set_status(w, u, aid, body.status)
    return w.view()


@app.post("/api/ws/{wid}/adr/{aid}/edit")
def edit(wid: str, aid: str, body: Edit, x_session: str = Header(""), x_demo_user: str = Header("dana")):
    w, u = ws(x_session, x_demo_user, wid, True)
    store.edit_decision(w, u, aid, body.decision)
    return w.view()


@app.post("/api/ws/{wid}/checklist/{cid}/toggle")
def toggle(wid: str, cid: str, x_session: str = Header(""), x_demo_user: str = Header("dana")):
    w, u = ws(x_session, x_demo_user, wid, True)
    store.toggle(w, u, cid)
    return w.view()


@app.post("/api/ws/{wid}/undo")
def undo(wid: str, x_session: str = Header(""), x_demo_user: str = Header("dana")):
    w, u = ws(x_session, x_demo_user, wid, True)
    store.undo(w, u)
    return w.view()


@app.post("/api/ws/{wid}/suggest")
def suggest_ep(wid: str, body: Suggest, request: Request, x_session: str = Header(""),
               x_demo_user: str = Header("dana")) -> dict[str, Any]:
    w, u = ws(x_session, x_demo_user, wid, True)
    summ = {"text": suggest.deterministic_summary(w.client, w.risks, w.plan), "source": llm.source_label(None), "ai": False}
    sug, source = None, llm.source_label(None)
    if body.use_llm and llm.enabled():
        try:
            summ = suggest.summary(w.client, w.risks, w.plan, visitor(request))
            sug, source = suggest.suggest_risk(w.brief, [r["title"] for r in w.risks], visitor(request))
        except llm.LimitReached:
            summ["source"] = source = "offline rules (free model limit reached)"
    w.suggestions = []
    if sug:
        w.suggestions.append({**sug, "id": len(w.audit) + 1, "source": source})
    w.log(u["id"], "ai_suggest", "risks", ai=bool(sug) or summ["ai"], source=source,
          detail=("suggestion " + ("kept" if sug and sug["valid"] else "rejected: " + (sug or {}).get("reason", "no model answer"))))
    return {"summary": summ, "suggestions": w.suggestions, "source": source, "audit": w.audit}


@app.post("/api/ws/{wid}/suggestion/accept")
def accept(wid: str, body: Accept, x_session: str = Header(""), x_demo_user: str = Header("dana")):
    w, u = ws(x_session, x_demo_user, wid, True)
    store.accept_suggestion(w, u, body.id)
    return w.view()


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


