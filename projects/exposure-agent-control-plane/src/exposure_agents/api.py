"""FastAPI surface for the exposure agent control plane."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import agents, config, evalrun, permissions

WEB_DIR = Path(__file__).resolve().parents[2] / "web"
DEFAULT_TENANT = "aurora-industrial"
DEFAULT_ROLE = "analyst"
DEFAULT_ACTOR = "demo.analyst"

app = FastAPI(title="Exposure agent control plane", version="0.1.0")


class ConfigureBody(BaseModel):
    config: dict


class RunBody(BaseModel):
    agent_id: str
    exposure_id: str | None = None


class DecideBody(BaseModel):
    decision: str


class ProbeBody(BaseModel):
    target_tenant: str
    action: str = "view_state"


def _role(role: str) -> str:
    if role not in permissions.ROLE_LEVEL:
        raise agents.ApiError(400, f"unknown role: {role}; use one of {', '.join(permissions.ROLES)}")
    return role


@app.exception_handler(agents.ApiError)
async def api_error_handler(_request, exc: agents.ApiError):
    return JSONResponse({"error": exc.message}, status_code=exc.status)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/meta")
def meta() -> dict:
    return {
        "title": "Exposure agent control plane",
        "tagline": (
            "Configure, run and audit tenant-scoped security AI agents across threat intelligence, "
            "exposure validation and the risk register."
        ),
        "notice": "Synthetic data: tenants, hosts and indicators are invented.",
        "defaults": {"tenant": DEFAULT_TENANT, "role": DEFAULT_ROLE, "actor": DEFAULT_ACTOR},
        "tenants": agents.domain.tenants(),
        "roles": permissions.ROLES,
        "actions": permissions.ACTION_ORDER,
        "modules": config.module_catalog(),
        "tools": config.tool_catalog(),
        "models": config.MODEL_LANES,
        "scopes": config.SCOPES,
        "guardrails": config.GUARDRAIL_MODES,
        "permissions": permissions.matrix(),
        "presets": config.default_configs(),
    }


@app.get("/api/state")
def state(
    x_tenant_id: str = Header(DEFAULT_TENANT, alias="X-Tenant-Id"),
    x_role: str = Header(DEFAULT_ROLE, alias="X-Role"),
) -> dict:
    role = _role(x_role)
    if not permissions.allowed(role, "view_state"):
        raise agents.ApiError(403, f"role {role} cannot view tenant state")
    return agents.state_view(x_tenant_id, role)


@app.post("/api/agent/configure")
def configure_agent(
    body: ConfigureBody,
    x_tenant_id: str = Header(DEFAULT_TENANT, alias="X-Tenant-Id"),
    x_role: str = Header(DEFAULT_ROLE, alias="X-Role"),
    x_actor: str = Header(DEFAULT_ACTOR, alias="X-Actor"),
):
    role = _role(x_role)
    result = agents.configure_agent(x_tenant_id, body.config, role, x_actor)
    if not result["ok"]:
        return JSONResponse(result, status_code=422)
    return result


@app.post("/api/agent/run")
def run_agent(
    body: RunBody,
    x_tenant_id: str = Header(DEFAULT_TENANT, alias="X-Tenant-Id"),
    x_role: str = Header(DEFAULT_ROLE, alias="X-Role"),
    x_actor: str = Header(DEFAULT_ACTOR, alias="X-Actor"),
    x_visitor_id: str = Header("", alias="X-Visitor-Id"),
) -> dict:
    role = _role(x_role)
    return agents.run_agent(x_tenant_id, body.agent_id, body.exposure_id, role, x_actor, visitor=x_visitor_id)


@app.post("/api/approvals/{approval_id}/decide")
def decide_approval(
    approval_id: str,
    body: DecideBody,
    x_tenant_id: str = Header(DEFAULT_TENANT, alias="X-Tenant-Id"),
    x_role: str = Header(DEFAULT_ROLE, alias="X-Role"),
    x_actor: str = Header(DEFAULT_ACTOR, alias="X-Actor"),
) -> dict:
    role = _role(x_role)
    return agents.decide_approval(x_tenant_id, approval_id, body.decision, x_actor, role)


@app.post("/api/permissions/probe")
def permissions_probe(
    body: ProbeBody,
    x_tenant_id: str = Header(DEFAULT_TENANT, alias="X-Tenant-Id"),
    x_role: str = Header(DEFAULT_ROLE, alias="X-Role"),
    x_actor: str = Header(DEFAULT_ACTOR, alias="X-Actor"),
) -> dict:
    role = _role(x_role)
    return agents.probe_access(x_tenant_id, body.target_tenant, body.action, role, x_actor)


@app.get("/api/deploy/profile")
def deploy_profile(
    mode: str = Query("saas"),
    x_role: str = Header(DEFAULT_ROLE, alias="X-Role"),
) -> dict:
    role = _role(x_role)
    if not permissions.allowed(role, "deployment_profile"):
        raise agents.ApiError(403, f"role {role} cannot read deployment profiles")
    try:
        profile = config.deployment_profile(mode, tenant_count=len(agents.domain.TENANTS))
    except ValueError as exc:
        raise agents.ApiError(400, str(exc)) from exc
    return {"mode": mode, "profile": profile}


@app.get("/api/eval")
def run_eval(
    x_role: str = Header(DEFAULT_ROLE, alias="X-Role"),
) -> dict:
    role = _role(x_role)
    if not permissions.allowed(role, "run_eval"):
        raise agents.ApiError(403, f"role {role} cannot run the eval")
    return evalrun.run_eval()


app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")
