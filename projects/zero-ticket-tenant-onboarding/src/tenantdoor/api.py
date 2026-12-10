from __future__ import annotations

from collections import OrderedDict
from dataclasses import asdict
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import audit, evaluate, fleet, intake, llm, plan, policy
from .samples import SAMPLES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="zero-ticket-tenant-onboarding", docs_url=None, redoc_url=None)
SESSIONS: OrderedDict[str, dict] = OrderedDict()
LOCK = Lock()
MAX_SESSIONS = 200

SESSION = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class SessionIn(BaseModel):
    session: str = SESSION


class RequestIn(SessionIn):
    request: str = Field(min_length=10, max_length=600)


class ApproveIn(SessionIn):
    approver: str = Field(default="", max_length=60)


class TenantIn(SessionIn):
    name: str = Field(max_length=60)


def state(session: str) -> dict:
    with LOCK:
        if session not in SESSIONS:
            SESSIONS[session] = {"pending": None, "tenants": fleet.seed(), "log": []}
            while len(SESSIONS) > MAX_SESSIONS:
                SESSIONS.popitem(last=False)
        SESSIONS.move_to_end(session)
        return SESSIONS[session]


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples() -> dict:
    return {"samples": [{"id": k, "title": t, "request": r} for k, (t, r) in SAMPLES.items()]}


@app.post("/api/request")
def request_tenant(body: RequestIn, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or "anon"
    reply, tier, label = llm.chat(intake.SYSTEM, body.request, intake.MAX_TOKENS, visitor)
    proposed = intake.model_json(reply)
    if reply and not proposed:
        label = f"{label}: reply was not usable JSON, rules used"
    spec, source, rejected = intake.merge(body.request, proposed)
    findings = policy.check(spec, body.request)
    decision = policy.decision(findings)
    steps = [] if decision == "blocked" else plan.steps(spec)
    st = state(body.session)
    st["pending"] = {"spec": spec, "decision": decision}
    audit.append(st["log"], spec.owner or "unknown requester", f"requested {spec.team}-{spec.environment}: {decision}")
    return {"spec": asdict(spec), "source": source, "rejected": rejected, "findings": findings, "decision": decision,
            "steps": steps, "minutes": sum(s["minutes"] for s in steps), "ticket_hours": plan.HOURS_BY_TICKET,
            "model": {"tier": tier, "label": label}}


@app.post("/api/provision")
def provision(body: ApproveIn) -> dict:
    st = state(body.session)
    pending = st["pending"]
    if not pending:
        raise HTTPException(409, "Send a request first.")
    if pending["decision"] == "blocked":
        raise HTTPException(409, "Blocked requests cannot be provisioned. Change the request and send it again.")
    spec = pending["spec"]
    if pending["decision"] == "needs approval":
        approver = body.approver.strip()
        if not approver:
            raise HTTPException(409, "This one needs a named approver.")
        if approver.lower() == spec.owner:
            raise HTTPException(409, "The requester cannot approve their own request.")
        audit.append(st["log"], approver, f"approved {spec.team}-{spec.environment}")
    name = f"{spec.team}-{spec.environment}"
    if any(t["name"] == name and t["state"] != "retired" for t in st["tenants"]):
        raise HTTPException(409, f"{name} already exists.")
    st["tenants"].insert(0, dict(zip(fleet.KEYS, (name, spec.owner, "active", spec.cloud_budget, 0, spec.token_budget, 0.0,
                                                  fleet.CURRENT_AKS, 0), strict=True)))
    audit.append(st["log"], "platform", f"provisioned {name} (simulated)")
    st["pending"] = None
    return {"name": name}


@app.post("/api/fleet")
def fleet_report(body: SessionIn) -> dict:
    st = state(body.session)
    return {**fleet.report(st["tenants"]), "log": st["log"][-12:], "log_intact": audit.intact(st["log"])}


def _tenant(st: dict, name: str) -> dict:
    for t in st["tenants"]:
        if t["name"] == name and t["state"] != "retired":
            return t
    raise HTTPException(404, "no live tenant by that name")


@app.post("/api/upgrade")
def upgrade(body: TenantIn) -> dict:
    st = state(body.session)
    tenant = _tenant(st, body.name)
    old, tenant["aks"] = tenant["aks"], fleet.CURRENT_AKS
    audit.append(st["log"], "platform", f"upgraded {body.name} from AKS {old} to {fleet.CURRENT_AKS} (simulated)")
    return {"ok": True}


@app.post("/api/retire")
def retire(body: TenantIn) -> dict:
    st = state(body.session)
    tenant = _tenant(st, body.name)
    steps = fleet.retire_steps(body.name)
    for step in steps:
        audit.append(st["log"], "platform", step)
    tenant["state"] = "retired"
    return {"steps": steps}


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.run()
