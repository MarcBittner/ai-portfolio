import os
import secrets
import threading
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Body, Cookie, FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import fhir
from .check import check
from .desk import REPORTS, Desk, Refused
from .read import rules_read
from .reports import trial

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
MAX_VISITORS = 500
MAX_BODY = 20_000
visitors: OrderedDict = OrderedDict()
visitors_lock = threading.Lock()


class Base(BaseModel):
    report: str = Field(max_length=10)
    who: str = Field(default="RAD", min_length=1, max_length=12, pattern=r"^[A-Za-z0-9 .-]+$")


class Decide(Base):
    remark: str = Field(max_length=20)
    action: Literal["accept", "refuse"]


class Edit(Base):
    section: Literal["findings", "summary"]
    index: int = Field(ge=0, le=20)
    text: str = Field(max_length=300)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            return JSONResponse({"detail": "The text sent is too long."}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'"
    return response


@app.exception_handler(Refused)
def refused(_, error: Refused):
    return JSONResponse({"detail": str(error)}, status_code=error.status)


def session(response: Response, sid):
    with visitors_lock:
        if sid not in visitors:
            sid = secrets.token_urlsafe(16)
            visitors[sid] = {"lock": threading.Lock(), "desks": {}}
            response.set_cookie("sid", sid, httponly=True, samesite="lax")
            while len(visitors) > MAX_VISITORS:
                visitors.popitem(last=False)
        visitors.move_to_end(sid)
        return visitors[sid]


def on_desk(response, sid, report, act=lambda desk: None, result=Desk.view):
    if report not in REPORTS:
        raise Refused(404, "There is no such report.")
    visitor = session(response, sid)
    with visitor["lock"]:
        desk = visitor["desks"].setdefault(report, Desk(REPORTS[report]))
        act(desk)
        return result(desk)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/reports")
def reports():
    return [{"id": r.id, "title": r.title, "findings": r.findings, "summary": r.summary} for r in REPORTS.values()]


@app.post("/api/check")
def run_check(body: Base, response: Response, sid: str = Cookie(default="")):
    return on_desk(response, sid, body.report)


@app.post("/api/decide")
def decide(body: Decide, response: Response, sid: str = Cookie(default="")):
    return on_desk(response, sid, body.report, lambda d: d.decide(body.remark, body.action, body.who))


@app.post("/api/edit")
def edit(body: Edit, response: Response, sid: str = Cookie(default="")):
    text = " ".join(body.text.split())
    return on_desk(response, sid, body.report,
                   lambda d: d.change(body.section, body.index, text, body.who, "Changed a sentence."))


@app.post("/api/sign")
def sign(body: Base, response: Response, sid: str = Cookie(default="")):
    return on_desk(response, sid, body.report, lambda d: d.sign(body.who))


@app.post("/api/reset")
def reset(response: Response, sid: str = Cookie(default="")):
    with visitors_lock:
        visitors.pop(sid, None)
    response.delete_cookie("sid")
    return {"ok": True}


@app.get("/api/fhir")
def as_fhir(report: str, response: Response, sid: str = Cookie(default="")):
    return on_desk(response, sid, report, result=Desk.as_fhir)


@app.post("/api/fhir/check")
def check_fhir(resource: Annotated[dict, Body()]):
    """Check a DiagnosticReport sent in. Nothing of it is kept, and only the plain rules read it."""
    missing = fhir.missing_fields(resource)
    if resource.get("resourceType") != "DiagnosticReport" or missing:
        raise Refused(422, f"Not a DiagnosticReport with its required fields: {', '.join(missing) or 'resourceType'}")
    parts = fhir.sentences_of(resource)
    if not parts or any(len(p) > 12 or any(len(s) > 300 for s in p) for p in parts):
        raise Refused(422, "presentedForm needs base64 text with a Findings: and an Impression: part, "
                           "at most 12 sentences of 300 characters each.")
    findings, summary = ([(s, rules_read(s)) for s in part] for part in parts)
    return {"read_by": "rules", "findings": parts[0], "summary": parts[1], **check(findings, summary)}


@lru_cache
def counts():
    return {reader: trial(reader) for reader in ("recorded", "rules")}


@app.get("/api/trial")
def trial_counts():
    return {reader: {"caught": c["faulty"] - len(c["missed"]), "faulty": c["faulty"],
                     "false_alarms": len(c["false_alarms"]), "clean": c["clean"]} for reader, c in counts().items()}


WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
