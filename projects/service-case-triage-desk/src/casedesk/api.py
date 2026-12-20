from __future__ import annotations

import json
from urllib.parse import parse_qs
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from casedesk import __version__, oauth, rules
from casedesk.data import SAMPLES
from casedesk.desk import Desk, DeskError
from casedesk.evaluate import evaluate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="service-case-triage-desk", version=__version__)
DESKS: OrderedDict[str, Desk] = OrderedDict()
V = "/services/data/v60.0"


def desk(req: Request) -> Desk:
    sid = req.headers.get("x-session", "anon")[:40]
    if sid not in DESKS:
        DESKS[sid] = Desk()
        while len(DESKS) > 200:
            DESKS.popitem(last=False)
    DESKS.move_to_end(sid)
    return DESKS[sid]


class Review(BaseModel):
    action: str
    category: str | None = None
    priority: str | None = None


def sf_error(status: int, errors: list[dict]) -> JSONResponse:
    return JSONResponse(errors, status_code=status)


def guard(req: Request, scope: str):
    status, claims, msg = oauth.check(req.headers.get("authorization"), scope)
    if status != 200:
        return sf_error(status, [{"errorCode": "INVALID_SESSION_ID" if status == 401 else "INSUFFICIENT_ACCESS",
                                  "message": msg}]), None
    return None, claims


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/services/oauth2/token")
async def token(req: Request):
    form = {k: v[0] for k, v in parse_qs((await req.body()).decode()).items()}
    if form.get("grant_type") != "client_credentials":
        return JSONResponse({"error": "unsupported_grant_type"}, status_code=400)
    t = oauth.issue(str(form.get("client_id", "")), str(form.get("client_secret", "")))
    if not t:
        return JSONResponse({"error": "invalid_client", "error_description": "invalid client credentials"},
                            status_code=400)
    return t


@app.post(V + "/sobjects/Case")
async def create_case(req: Request):
    err, claims = guard(req, "case:create")
    if err:
        return err
    try:
        data = await req.json()
    except ValueError:
        return sf_error(400, [{"errorCode": "JSON_PARSER_ERROR", "message": "Body is not valid JSON"}])
    q = req.query_params
    try:
        c = desk(req).create(data, claims["cid"], q.get("model", "1") != "0", q.get("simulate", ""))
    except DeskError as e:
        return sf_error(e.status, json.loads(e.msg))
    return JSONResponse({"id": c["id"], "success": True, "case": c}, status_code=201)


@app.get(V + "/sobjects/Case/{cid}")
def get_case(cid: str, req: Request):
    err, _ = guard(req, "case:read")
    if err:
        return err
    c = desk(req).cases.get(cid)
    return c or sf_error(404, [{"errorCode": "NOT_FOUND", "message": "Provided external ID field does not exist"}])


@app.get(V + "/query")
def query(req: Request):
    err, _ = guard(req, "case:read")
    if err:
        return err
    rows = list(desk(req).cases.values())
    return {"totalSize": len(rows), "done": True, "records": rows}


@app.post("/api/cases/{cid}/review")
def review(cid: str, body: Review, req: Request):
    try:
        return desk(req).review(cid, body.action, body.category, body.priority, "agent")
    except DeskError as e:
        return JSONResponse({"error": e.msg}, status_code=e.status)


@app.get("/api/state")
def state(req: Request):
    d = desk(req)
    qs = {q: [c for c in d.cases.values() if c["queue"] == q] for q in rules.QUEUES}
    return {"queues": qs, "audit": d.audit, "samples": SAMPLES, "routing": rules.ROUTING,
            "clients": {k: v["scopes"] for k, v in oauth.CLIENTS.items()}}


@app.get("/api/eval")
def eval_():
    return evaluate()


@app.post("/api/reset")
def reset(req: Request):
    DESKS.pop(req.headers.get("x-session", "anon")[:40], None)
    return {"ok": True}
