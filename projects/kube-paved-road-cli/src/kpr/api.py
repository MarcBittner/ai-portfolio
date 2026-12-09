import hashlib
import json
import pathlib
import time
from collections import OrderedDict

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from kpr import core, evaluate, gateway, memo
from kpr.samples import SAMPLES

app = FastAPI(title="Kubernetes paved road")
STATIC = pathlib.Path(__file__).parent / "static"
PLANS: OrderedDict[str, dict] = OrderedDict()
AUDIT: list[dict] = []


class PlanIn(BaseModel):
    text: str = Field(min_length=3, max_length=2000)
    fix: bool = False
    model: bool = False


class MemoCheck(BaseModel):
    plan_id: str
    text: str = Field(max_length=4000)


class Act(BaseModel):
    plan_id: str
    action: str = Field(pattern="^(approve|open_change)$")
    approver: str = Field(default="", max_length=60)


def _visitor(req: Request) -> str:
    return req.headers.get("x-forwarded-for", req.client.host if req.client else "").split(",")[0].strip()


def _plan(pid: str) -> dict:
    if pid not in PLANS:
        raise HTTPException(404, "plan expired; build it again")
    return PLANS[pid]


def _audit(pid: str, plan: dict, action: str, result: str) -> None:
    prev = AUDIT[-1]["hash"] if AUDIT else "0" * 12
    e = {"at": time.strftime("%H:%M:%S", time.gmtime()), "service": plan["name"], "action": action, "result": result,
         "plan": pid, "prev": prev}
    e["hash"] = hashlib.sha256(json.dumps(e, sort_keys=True).encode()).hexdigest()[:12]
    AUDIT.append(e)
    del AUDIT[:-200]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text()


@app.get("/api/config")
def config():
    return {"llm_gateway": gateway.configured(), "samples": SAMPLES}


@app.post("/api/plan")
def make_plan(body: PlanIn, req: Request):
    r = core.plan(body.text, body.fix, body.model, _visitor(req))
    spec = r.pop("spec")
    pid = hashlib.sha256(json.dumps(spec.dict(), sort_keys=True).encode()).hexdigest()[:10]
    # approval survives a rebuild only when the spec is byte-identical
    kept = PLANS.get(pid, {}).get("approved_by", "")
    PLANS[pid] = {"name": spec.name, "spec": spec, "blocked": len(r["findings"]), "approved_by": kept}
    while len(PLANS) > 500:
        PLANS.popitem(last=False)
    return r | {"plan_id": pid, "name": spec.name, "memo": memo.write(spec, False)}


@app.post("/api/memo/{plan_id}")
def model_memo(plan_id: str, req: Request):
    return memo.write(_plan(plan_id)["spec"], True, _visitor(req))


@app.post("/api/memo-check")
def memo_check(body: MemoCheck):
    return memo.verify(body.text, memo.facts(_plan(body.plan_id)["spec"]))


@app.post("/api/act")
def act(body: Act):
    p = _plan(body.plan_id)
    if body.action == "approve":
        if p["blocked"]:
            status, detail = "refused", f"{p['blocked']} blocking finding(s) are open"
        elif not body.approver.strip():
            status, detail = "refused", "an approver name is required"
        else:
            p["approved_by"] = body.approver.strip()
            status, detail = "approved", f"approved by {p['approved_by']}"
    elif not p["approved_by"]:
        status, detail = "refused", "not approved yet"
    else:
        status, detail = "opened (simulated)", f"change request for {p['name']}; nothing touches a cluster"
    _audit(body.plan_id, p, body.action, status)
    return {"status": status, "detail": detail}


@app.get("/api/audit")
def audit():
    return AUDIT[-20:]


@app.get("/api/eval")
def eval_report():
    return evaluate.run()
