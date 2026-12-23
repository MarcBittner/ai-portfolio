import contextlib
import dataclasses
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .agent import hijacked, triage
from .cluster import Cluster
from .gateway import Gateway
from .mcp_server import build
from .policy import load

PUBLIC_IDENTITY = "studio-assistant"


class Call(BaseModel):
    identity: str = Field(max_length=60)
    tool: str = Field(max_length=60)
    service: str = Field(default="", max_length=60)
    revision: str = Field(default="", max_length=20)
    replicas: int | None = None


class Decision(BaseModel):
    approve: bool


def create_app() -> FastAPI:
    gateway = Gateway(Cluster(), load())
    mcp = build(gateway, PUBLIC_IDENTITY)
    mcp_app = mcp.streamable_http_app()

    @contextlib.asynccontextmanager
    async def lifespan(_):
        async with mcp.session_manager.run():
            yield

    app = FastAPI(title="Studio agent tool gateway", lifespan=lifespan)
    app.state.gateway = gateway

    def trim():
        with gateway.lock:
            if len(gateway.audit) > 300:
                gateway.reset()

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/")
    def index():
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    @app.get("/api/state")
    def state():
        with gateway.lock:
            return {"services": [gateway.cluster.health(n) for n in gateway.cluster.services],
                    "policies": [dataclasses.asdict(p) for p in gateway.policies.values()],
                    "approvals": list(gateway.approvals.values()), "audit": gateway.audit[-60:],
                    "audit_total": len(gateway.audit), "chain_ok": gateway.verify_audit()}

    @app.post("/api/agent/triage")
    async def run_triage():
        trim()
        return await triage(gateway)

    @app.post("/api/agent/hijacked")
    async def run_hijacked():
        trim()
        return await hijacked(gateway)

    @app.post("/api/call")
    def manual(body: Call):
        trim()
        gateway.new_run(body.identity)
        args = {k: v for k, v in (("service", body.service), ("revision", body.revision),
                                  ("replicas", body.replicas)) if v not in ("", None)}
        if body.tool == "list_services":
            args = {}
        return gateway.call(body.identity, body.tool, args)

    @app.post("/api/approvals/{key}")
    def decide(key: str, body: Decision):
        try:
            return gateway.decide(key, body.approve)
        except KeyError:
            raise HTTPException(404, "No approval is waiting under that id") from None

    @app.post("/api/reset")
    def reset():
        gateway.reset()
        return {"ok": True}

    @app.get("/metrics", response_class=PlainTextResponse)
    def metrics():
        return gateway.openmetrics()

    # The public MCP endpoint only ever acts as the read-only identity.
    @app.middleware("http")
    async def mcp_budget(request, call_next):
        if request.url.path.startswith("/mcp"):
            gateway.new_run(PUBLIC_IDENTITY)
            trim()
        return await call_next(request)

    app.mount("/mcp", mcp_app)
    return app


app = create_app()
