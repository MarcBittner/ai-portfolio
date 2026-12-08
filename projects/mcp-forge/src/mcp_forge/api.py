"""FastAPI app: the agent API, the UI, and the MCP server at /mcp.

  GET  /health     liveness
  GET  /providers  model routing / availability (never exposes keys)
  GET  /tools      live tool list fetched from the MCP server
  GET  /examples   the three guided demo tasks
  POST /run        task -> agent trace
  ANY  /mcp        MCP streamable HTTP endpoint (connect your own client)
"""

import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from mcp_forge import __version__, llm
from mcp_forge.agent import MAX_TOOL_CALLS, run_agent
from mcp_forge.client import default_transport, list_tool_specs, open_session
from mcp_forge.examples import EXAMPLES
from mcp_forge.server import MAX_BODY, build_server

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

    app = FastAPI(title="mcp-forge", version=__version__, lifespan=lifespan)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__,
                "transport": default_transport(), "provider": llm.resolve_order()[0]}

    @app.get("/providers")
    def providers() -> dict:
        return llm.providers_status()

    @app.get("/tools")
    async def tools() -> dict:
        async with open_session(default_transport(), _self_url()) as session:
            specs = await list_tool_specs(session)
        return {"transport": default_transport(), "count": len(specs), "tools": specs}

    @app.get("/examples")
    def examples() -> dict:
        return {"examples": EXAMPLES}

    @app.post("/run")
    async def run(req: RunRequest) -> dict:
        try:
            return await run_agent(req.task, provider=req.provider,
                                   transport=default_transport(), url=_self_url())
        except Exception as exc:
            raise HTTPException(502, f"agent run failed: {type(exc).__name__}") from exc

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
    return os.environ.get("MCP_FORGE_URL", f"http://127.0.0.1:{port}/mcp")


app = create_app()
