from collections import OrderedDict
from pathlib import Path
from threading import Lock
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, audit, data, evaluate, llm

app = FastAPI(title="Route exception agent")
STATIC = Path(__file__).parent / "static"
RUNS: OrderedDict[str, dict] = OrderedDict()
AUDIT: list[dict] = []
LOCK = Lock()


class RunIn(BaseModel):
    use_model: bool = True


class CheckIn(BaseModel):
    proposal: dict


class DecideIn(BaseModel):
    approve: bool
    supervisor: str = Field("Demo supervisor", max_length=40)
    reason: str = Field("", max_length=200)


def _known(wo_id: str) -> None:
    if wo_id not in data.WORK_ORDERS:
        raise HTTPException(404, "unknown work order")


def _keep(result: dict) -> dict:
    run_id = uuid4().hex[:8]
    with LOCK:
        RUNS[run_id] = result
        while len(RUNS) > 200:
            RUNS.popitem(last=False)
        audit.append(AUDIT, event="proposed" if result["status"] == "awaiting_supervisor" else "blocked by rules",
                     work_order=result["wo_id"], by=result["label"], action=result["proposal"]["action"])
        del AUDIT[:-500]
    return {**result, "run_id": run_id}


@app.get("/health")
def health():
    return {"ok": True, "gateway_configured": llm.available()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/work-orders")
def work_orders():
    return {"work_orders": [{"id": i, **w} for i, w in data.WORK_ORDERS.items()], "trucks": data.TRUCKS}


@app.post("/api/work-orders/{wo_id}/run")
def run(wo_id: str, body: RunIn, request: Request):
    _known(wo_id)
    fwd = request.headers.get("x-forwarded-for", "")
    return _keep(agent.run(wo_id, body.use_model, fwd.split(",")[-1].strip() or (request.client.host if request.client else "")))


@app.post("/api/work-orders/{wo_id}/check")
def check(wo_id: str, body: CheckIn):
    """Judge a plan typed by a person, or by an agent that followed the planted note."""
    _known(wo_id)
    prop = agent.parse(body.proposal)
    if prop is None:
        raise HTTPException(422, "unreadable plan")
    ctx = agent.run_tools(wo_id)
    return _keep({"wo_id": wo_id, **{k: ctx[k] for k in ("clean_note", "injection", "pii", "docs", "withheld", "trace")}, **agent.judge(ctx, prop),
                  "source": "typed", "tier": "-", "label": "typed-in plan", "note": "Typed in, to test the rules.", "model_calls": 0,
                  "tokens_est": 0, "token_budget": agent.TOKEN_BUDGET, "prompt_version": agent.PROMPT_VERSION})


@app.post("/api/runs/{run_id}/decide")
def decide(run_id: str, body: DecideIn):
    with LOCK:
        result = RUNS.get(run_id)
        if result is None:
            raise HTTPException(404, "unknown or expired run")
        if result["status"] == "blocked":
            raise HTTPException(409, "blocked plans cannot be approved: " + "; ".join(c["detail"] for c in result["checks"] if not c["ok"]))
        if result["status"] != "awaiting_supervisor":
            raise HTTPException(409, f"this plan was already {result['status']}")
        if not body.approve and not body.reason.strip():
            raise HTTPException(422, "a rejection needs a reason")
        result["status"] = "approved" if body.approve else "rejected"
        audit.append(AUDIT, event=result["status"], work_order=result["wo_id"], by=body.supervisor,
                     action=result["proposal"]["action"], reason=body.reason)
        p = result["proposal"]
        actions = []
        if body.approve:
            actions.append(f"{result['wo_id']}: {result['action_text']}" + (f" ({p['truck']})" if p["truck"] else ""))
            if p["fee"]:
                actions.append(f"Add ${p['fee']:g} blocked service fee, photo attached")
            if p["customer_message"]:
                actions.append(f"Queue customer message: {p['customer_message']}")
    return {"status": result["status"], "actions": actions}


@app.get("/api/audit")
def audit_log():
    with LOCK:
        return {"entries": AUDIT[-8:], "intact": audit.intact(AUDIT)}


@app.get("/api/eval")
def eval_report():
    return evaluate.run()
