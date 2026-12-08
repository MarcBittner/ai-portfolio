"""FastAPI app: the agent API, the UI, and the MCP server at /mcp.

  GET  /health     liveness
  GET  /customers  the three synthetic engagements and the stage tasks
  GET  /providers  model routing / availability (never exposes keys)
  GET  /tools      live tool list fetched from the MCP server
  POST /run        task -> agent trace + view (plan, artefact, validation, payoff)
  POST /narrate/{id}  model-phrased summary of a run (gateway), computed summary otherwise
  GET  /eval       offline eval table (candidates, diagnosis, risks)
  ANY  /mcp        MCP streamable HTTP endpoint (connect your own client)
"""

import asyncio
import hashlib
import json
import os
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from waf import __version__, evalrun, llm
from waf.agent import MAX_TOOL_CALLS, run_agent
from waf.client import default_transport, list_tool_specs, open_session
from waf.data import CUSTOMERS, process_log, samples
from waf.examples import EXAMPLES, STAGE_TASKS
from waf.narrate import narrate
from waf.server import MAX_BODY, build_server

_STATIC = Path(__file__).parent / "static"


class RunRequest(BaseModel):
    task: str = Field(min_length=1, max_length=8000)
    provider: str | None = Field(default="auto", max_length=32)


class _BodyLimit:
    """Pure-ASGI request cap; also maps /mcp to the mounted MCP app's /mcp/."""

    def __init__(self, app, limit: int):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        if scope["path"] == "/mcp":
            scope = {**scope, "path": "/mcp/", "raw_path": b"/mcp/"}
        declared = dict(scope["headers"]).get(b"content-length")
        if declared is None:
            if scope["method"] in ("POST", "PUT", "PATCH"):
                return await self._reject(send, 411, "content-length required")
        elif not declared.isdigit():
            return await self._reject(send, 400, "bad content-length")
        elif int(declared) > self.limit:
            return await self._reject(send, 413, "request body too large")
        await self.app(scope, receive, send)

    async def _reject(self, send, status: int, detail: str):
        body = json.dumps({"detail": detail}).encode()
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"),
                                (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})


def create_app() -> _BodyLimit:
    mcp_server = build_server(streamable_http_path="/")
    mcp_app = mcp_server.streamable_http_app()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        async with mcp_server.session_manager.run():
            yield

    app = FastAPI(title="workflow-automation-finder", version=__version__, lifespan=lifespan)

    facts: OrderedDict[str, str] = OrderedDict()

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__,
                "gateway": bool(os.environ.get("LLM_GATEWAY_URL")),
                "transport": default_transport(), "provider": llm.resolve_order()[0]}

    @app.get("/providers")
    def providers() -> dict:
        return llm.providers_status()

    @app.get("/tools")
    async def tools() -> dict:
        async with open_session(default_transport(), _self_url()) as session:
            specs = await list_tool_specs(session)
        return {"transport": default_transport(), "count": len(specs), "tools": specs}

    @app.get("/customers")
    def customers() -> dict:
        return {"examples": EXAMPLES, "stage_tasks": STAGE_TASKS, "customers": {
            cid: {"name": c["name"], "sector": c["sector"], "request": c["request"],
                  "source": c["environment"]["source"], "target": c["environment"]["target"],
                  "webhooks": c["environment"]["webhooks"],
                  "log_rows": len(process_log(cid)), "deliveries": len(samples(cid))}
            for cid, c in CUSTOMERS.items()}}

    @app.get("/eval")
    def eval_table() -> dict:
        return evalrun.run()

    @app.post("/run")
    async def run(req: RunRequest) -> dict:
        try:
            result = await run_agent(req.task, provider=req.provider,
                                     transport=default_transport(), url=_self_url())
        except Exception as exc:
            raise HTTPException(502, f"agent run failed: {type(exc).__name__}") from exc
        text = result["view"]["facts"]
        fid = hashlib.sha256(text.encode()).hexdigest()[:16]
        facts[fid] = text
        while len(facts) > 200:
            facts.popitem(last=False)
        result["facts_id"] = fid
        return result

    @app.post("/narrate/{facts_id}")
    async def narrate_run(facts_id: str, request: Request) -> dict:
        text = facts.get(facts_id)
        if text is None:
            raise HTTPException(404, "unknown run")
        visitor = (request.headers.get("x-forwarded-for", "").split(",")[0].strip()
                   or (request.client.host if request.client else ""))
        return await asyncio.to_thread(narrate, text, visitor)

    @app.get("/limits")
    def limits() -> dict:
        return {"max_tool_calls": MAX_TOOL_CALLS, "max_request_bytes": MAX_BODY}

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(_STATIC / "index.html")

    app.mount("/mcp", mcp_app)
    app.mount("/static", StaticFiles(directory=_STATIC), name="static")
    return _BodyLimit(app, MAX_BODY)


def _self_url() -> str:
    port = os.environ.get("PORT", "8000")
    return os.environ.get("WAF_URL", f"http://127.0.0.1:{port}/mcp")


app = create_app()
