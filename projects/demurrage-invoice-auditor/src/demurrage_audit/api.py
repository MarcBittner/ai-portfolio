from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from demurrage_audit import __version__, data, rules
from demurrage_audit.desk import Desk, DeskError
from demurrage_audit.evaluate import evaluate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="demurrage-invoice-auditor", version=__version__)
DESKS: OrderedDict[str, Desk] = OrderedDict()


class NoticeReq(BaseModel):
    text: str


class ApproveReq(BaseModel):
    approver: str = ""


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
def state():
    inv = data.INVOICE
    return {"invoice": {**inv, "issued": inv["issued"].isoformat()}, "tariff": data.TARIFF,
            "notices": data.NOTICES, "rules": rules.RULES,
            "lines": [dict(zip(("line", "container", "charge", "from", "to", "rate"), ln, strict=True))
                      for ln in data.LINES]}


@app.post("/api/audit")
def run_audit(request: Request):
    d = desk(request)
    out = d.run()
    d.log("rules", "invoice_audited", f"dispute ${out['totals']['dispute']:,}")
    return out


@app.post("/api/notice/read")
def notice_read(req: NoticeReq, request: Request):
    return desk(request).read(req.text[:500], _visitor(request))


@app.post("/api/notice/apply")
def notice_apply(req: ApproveReq, request: Request):
    return desk(request).apply(req.approver)


@app.post("/api/dispute/draft")
def dispute_draft(request: Request):
    return desk(request).draft(_visitor(request))


@app.post("/api/dispute/send")
def dispute_send(req: ApproveReq, request: Request):
    return desk(request).send(req.approver)


@app.get("/api/log")
def log(request: Request):
    d = desk(request)
    return {"entries": d.audit, "chain_ok": d.verify_chain()}


@app.get("/api/eval")
def eval_():
    return evaluate()
