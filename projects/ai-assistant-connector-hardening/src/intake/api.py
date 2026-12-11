from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from intake import __version__
from intake.data import APPROVERS, AS_OF, POLICY, SCOPES
from intake.desk import Desk, DeskError
from intake.evaluate import evaluate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="ai-assistant-connector-hardening", version=__version__)
DESKS: OrderedDict[str, Desk] = OrderedDict()


class ReviewReq(BaseModel):
    model: bool = True


class DecideReq(BaseModel):
    approver: str
    choice: str = "approve"


class CustomReq(BaseModel):
    tool: str = "Custom tool"
    doc: str
    scopes: list[str] = []
    requester: str = "visitor"


class GrantReq(BaseModel):
    request: str
    scope: str


@app.exception_handler(DeskError)
def _err(_, e: DeskError):
    return JSONResponse({"detail": e.reason}, status_code=e.status)


def desk(request: Request) -> Desk:
    sid = request.headers.get("x-session", "default")[:40]
    if sid not in DESKS:
        DESKS[sid] = Desk()
        while len(DESKS) > 50:
            DESKS.popitem(last=False)
    DESKS.move_to_end(sid)
    return DESKS[sid]


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(request: Request):
    d = desk(request)
    return {"as_of": AS_OF, "policy": POLICY, "approvers": APPROVERS, "scopes": SCOPES,
            "requests": list(d.reqs.values()), "live": d.live, "drift": d.drift()}


@app.post("/api/reset")
def reset(request: Request):
    DESKS[request.headers.get("x-session", "default")[:40]] = Desk()
    return {"ok": True}


@app.post("/api/requests/{rid}/review")
def run_review(rid: str, req: ReviewReq, request: Request):
    return desk(request).run_review(rid, req.model, _visitor(request))


@app.post("/api/requests/{rid}/note")
def note(rid: str, request: Request):
    return desk(request).note(rid, _visitor(request))


@app.post("/api/requests/{rid}/propose")
def propose(rid: str, request: Request):
    return desk(request).propose(rid)


@app.post("/api/requests/{rid}/decide")
def decide(rid: str, req: DecideReq, request: Request):
    return desk(request).decide(rid, req.approver, req.choice)


@app.post("/api/custom")
def custom(req: CustomReq, request: Request):
    return desk(request).add_custom(req.tool, req.doc, req.scopes, req.requester)


@app.get("/api/drift")
def drift(request: Request):
    return desk(request).drift()


@app.post("/api/drift/grant")
def grant(req: GrantReq, request: Request):
    return desk(request).grant_extra(req.request, req.scope)


@app.post("/api/drift/revert/{rid}")
def revert(rid: str, request: Request):
    return desk(request).revert(rid)


@app.get("/api/evidence.json")
def evidence(request: Request):
    return JSONResponse(desk(request).evidence())


@app.get("/api/audit")
def audit(request: Request):
    return desk(request).audit


@app.get("/api/eval")
def eval_():
    return evaluate()
