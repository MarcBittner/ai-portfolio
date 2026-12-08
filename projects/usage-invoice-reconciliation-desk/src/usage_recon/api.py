from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

from usage_recon import __version__, agent, billing, notice, recon
from usage_recon.data import AGENT_REQUESTS, AS_OF, METRIC_NAME, TENANTS
from usage_recon.desk import Desk, DeskError
from usage_recon.evaluate import evaluate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="usage-invoice-reconciliation-desk", version=__version__)
DESKS: OrderedDict[str, Desk] = OrderedDict()


class ScanReq(BaseModel):
    verifier: bool = True


class SendReq(BaseModel):
    approver: str
    note: str = ""


class TenantReq(BaseModel):
    tenant: str


class AgentReq(BaseModel):
    tenant: str
    text: str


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


def _tenant(t: str) -> str:
    if t not in TENANTS:
        raise DeskError(404, "unknown tenant")
    return t


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    return {"as_of": AS_OF, "metrics": METRIC_NAME, "invoices": recon.invoices(),
            "requests": AGENT_REQUESTS, "tenants": {k: v["name"] for k, v in TENANTS.items()},
            "price_changes": notice.changes()}


@app.post("/api/reset")
def reset(request: Request):
    DESKS[request.headers.get("x-session", "default")[:40]] = Desk()
    return {"ok": True}


@app.post("/api/scan")
def scan(req: ScanReq):
    res = recon.run(req.verifier)
    return {"findings": res, "raw": len(recon.scan()), "verified": sum(c["verdict"] == "verified" for c in recon.verify(recon.scan()))}


@app.post("/api/explain")
def explain(req: TenantReq, request: Request):
    out = recon.explain(_tenant(req.tenant), _visitor(request))
    desk(request).log("template" if out["summary"]["tier"] == "offline" else "model", "invoice_explained", req.tenant)
    return out


@app.post("/api/agent")
def agent_call(req: AgentReq, request: Request):
    _tenant(req.tenant)
    intent = agent.propose(req.text[:300], _visitor(request))
    dec = agent.decide(req.tenant, intent)
    desk(request).log("agent", f"{intent['action']}:{dec['decision']}", f"{req.tenant} via {intent['source']}")
    return {"intent": intent, **dec}


@app.post("/api/notice/draft")
def notice_draft(request: Request):
    b = notice.draft(_visitor(request))
    desk(request).set_brief(b)
    return b


@app.post("/api/notice/send")
def notice_send(req: SendReq, request: Request):
    return desk(request).send(req.approver, req.note)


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


@app.get("/api/invoice/{tenant}")
def invoice(tenant: str):
    _tenant(tenant)
    return {"lines": billing.expected(tenant)["lines"], "usage": billing.expected(tenant)["usage"]}
