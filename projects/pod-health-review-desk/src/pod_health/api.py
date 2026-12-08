from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

from pod_health import __version__, evalgate, memo, review, risk
from pod_health.data import AS_OF, ITEMS, PEOPLE, UNFAIR_SAMPLE
from pod_health.desk import Desk, DeskError
from pod_health.evaluate import evaluate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="pod-health-review-desk", version=__version__)
DESKS: OrderedDict[str, Desk] = OrderedDict()


class ScanReq(BaseModel):
    verifier: bool = True


class SendReq(BaseModel):
    approver: str
    note: str = ""


class CheckReq(BaseModel):
    who: str
    text: str


class ExplainReq(BaseModel):
    name: str


@app.exception_handler(DeskError)
def _desk_error(_, e: DeskError):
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
    return {"as_of": AS_OF, "people": {k: {"name": v["name"], "role": v["role"]} for k, v in PEOPLE.items()},
            "items": ITEMS, "load": risk.load(), "sent": d.sent, "unfair_sample": UNFAIR_SAMPLE,
            "reviewable": ["elena", "tomas", "marcus", "hana", "dev"], "gate": evalgate.table()}


@app.post("/api/reset")
def reset(request: Request):
    DESKS[request.headers.get("x-session", "default")[:40]] = Desk()
    return {"ok": True}


@app.post("/api/scan")
def scan(req: ScanReq):
    res = risk.run(req.verifier)
    return {"findings": res, "raw": len(risk.scan()),
            "verified": sum(r["verdict"] == "verified" for r in risk.verify(risk.scan()))}


@app.post("/api/memo/draft")
def memo_draft(request: Request):
    m = memo.draft(_visitor(request))
    desk(request).set_memo(m)
    return m


@app.post("/api/memo/validate")
def memo_validate(req: ExplainReq):
    return {"problems": memo.validate(req.name, memo.facts())}


@app.post("/api/memo/send")
def memo_send(req: SendReq, request: Request):
    return desk(request).send(req.approver, req.note)


@app.post("/api/review/draft")
def review_draft(req: ExplainReq, request: Request):
    if req.name not in PEOPLE:
        raise DeskError(404, "unknown engineer")
    out = review.draft(req.name, _visitor(request))
    desk(request).log("model" if out["draft"]["tier"] != "offline" else "template", "review_drafted", req.name)
    return out


@app.post("/api/review/check")
def review_check(req: CheckReq):
    if req.who not in PEOPLE:
        raise DeskError(404, "unknown engineer")
    return review.check(req.who, req.text)


@app.post("/api/gate/explain")
def gate_explain(req: ExplainReq, request: Request):
    try:
        return evalgate.explain(req.name, _visitor(request))
    except KeyError as e:
        raise DeskError(404, "unknown candidate") from e


@app.get("/api/audit")
def audit(request: Request):
    d = desk(request)
    return {"entries": d.audit, "chain_ok": d.verify_chain()}


@app.get("/api/eval")
def eval_():
    return evaluate()


@app.get("/api/eval.json", include_in_schema=False)
def eval_json():
    return PlainTextResponse(json.dumps(evaluate(), indent=2))
