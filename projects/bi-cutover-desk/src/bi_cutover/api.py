import csv
import io
import secrets
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import core

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="BI cutover desk", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

DB = core.database()
LOCK = threading.Lock()
SESSIONS: OrderedDict[str, dict] = OrderedDict()


def session(request: Request, response: Response) -> dict:
    sid = request.cookies.get("sid", "")
    with LOCK:
        if sid not in SESSIONS:
            sid = secrets.token_urlsafe(16)
            SESSIONS[sid] = {"overrides": {}, "definitions": {}, "signed": {}}
            response.set_cookie("sid", sid, httponly=True, samesite="lax")
            while len(SESSIONS) > 500:
                SESSIONS.popitem(last=False)
        SESSIONS.move_to_end(sid)
        return SESSIONS[sid]


@app.middleware("http")
async def no_store(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


def definition(s: dict, rid: str) -> dict:
    if rid not in core.CHECKED:
        raise HTTPException(404, "report: no old query is on file for this report")
    return s["definitions"].get(rid, core.DEFAULTS)


@app.get("/api/state")
def state(request: Request, response: Response):
    s = session(request, response)
    reports = core.assess(s["overrides"])
    for r in reports:
        r["signed_by"] = s["signed"].get(r["id"])
    counts = {d: sum(r["decision"] == d for r in reports) for d in core.DECISIONS}
    with LOCK:
        checked = [{"id": i, "name": next(r[1] for r in core.REPORTS if r[0] == i),
                    "differences": len(core.validate(DB, i, definition(s, i))["differences"]),
                    "signed_by": s["signed"].get(i)} for i in core.CHECKED]
    return {"reports": reports, "counts": counts, "days": sum(r["days"] for r in reports),
            "days_if_all": sum(core.EFFORT[r["complexity"]] / 2 for r in reports), "checked": checked,
            "options": core.OPTIONS}


class Override(BaseModel):
    decision: str
    reason: str = Field(max_length=200)


@app.post("/api/reports/{rid}/decision")
def decide(rid: str, body: Override, request: Request, response: Response):
    s = session(request, response)
    if rid not in {r[0] for r in core.REPORTS}:
        raise HTTPException(404, "report: unknown id")
    if body.decision not in core.DECISIONS:
        raise HTTPException(422, "decision: use Rebuild, Merge or Retire")
    if len(body.reason.strip()) < 5:
        raise HTTPException(422, "reason: write why, at least 5 characters")
    s["overrides"][rid] = {"decision": body.decision, "reason": body.reason.strip()}
    return {"ok": True}


@app.get("/api/validate/{rid}")
def validate(rid: str, request: Request, response: Response):
    s = session(request, response)
    return _check(s, rid)


class Definition(BaseModel):
    date: str = "order"
    cancelled: str = "exclude"
    returns: str = "subtract"


@app.post("/api/validate/{rid}")
def rebuild(rid: str, body: Definition, request: Request, response: Response):
    s = session(request, response)
    definition(s, rid)
    d = body.model_dump()
    for name, value in d.items():
        if value not in core.OPTIONS[name]["values"]:
            raise HTTPException(422, f"{name}: unknown value")
    s["definitions"][rid] = d
    s["signed"].pop(rid, None)
    return _check(s, rid)


def _check(s: dict, rid: str) -> dict:
    with LOCK:
        return core.validate(DB, rid, definition(s, rid)) | {"signed_by": s["signed"].get(rid)}


class Signoff(BaseModel):
    name: str = Field(max_length=60)


@app.post("/api/signoff/{rid}")
def signoff(rid: str, body: Signoff, request: Request, response: Response):
    s = session(request, response)
    check = _check(s, rid)
    if check["differences"]:
        raise HTTPException(409, f"Refused: {len(check['differences'])} figures still differ from the old report")
    if len(body.name.strip()) < 2:
        raise HTTPException(422, "name: write who signs off")
    s["signed"][rid] = body.name.strip()
    return {"ok": True}


@app.get("/api/plan.csv")
def plan_csv(request: Request, response: Response):
    s = session(request, response)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["id", "report", "owner", "decision", "why", "complexity", "rebuild_days", "signed_off_by"])
    for r in core.assess(s["overrides"]):
        cells = [r["id"], r["name"], r["owner"], r["decision"], r["why"], r["complexity"], r["days"],
                 s["signed"].get(r["id"], "")]
        # a leading = + - @ would run as a formula in a spreadsheet
        w.writerow(["'" + c if isinstance(c, str) and c[:1] in "=+-@" else c for c in cells])
    headers = {"Content-Disposition": "attachment; filename=migration-plan.csv"}
    out_response = Response(out.getvalue(), media_type="text/csv", headers=headers)
    out_response.raw_headers += [h for h in response.raw_headers if h[0] == b"set-cookie"]
    return out_response


class Question(BaseModel):
    question: str = Field(max_length=240)


@app.post("/api/ask")
def ask(body: Question):
    with LOCK:
        return core.ask(DB, body.question)
