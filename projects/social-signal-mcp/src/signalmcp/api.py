"""FastAPI app: ingestion API, question endpoint, eval, UI, and the MCP server at /mcp."""

import json
import os
import uuid
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from signalmcp import __version__, agent, corpus, evalrun, llm
from signalmcp.server import MAX_BODY, build_server
from signalmcp.state import STATE
from signalmcp.store import MAX_BATCH

_STATIC = Path(__file__).parent / "static"

EXAMPLES = [
    {"id": "trend", "label": "What is happening with Quark Sneakers?",
     "question": "What is happening with Quark Sneakers over the last 3 days?"},
    {"id": "lumen", "label": "What is happening with Lumen Bikes today?",
     "question": "What is happening with Lumen Bikes today?"},
    {"id": "compare", "label": "Compare all brands this week",
     "question": "Compare all brands over the last 7 days"},
    {"id": "status", "label": "Is the feed healthy and fresh?",
     "question": "How is the ingest pipeline: freshness, duplicates, rejected records?"},
    {"id": "abstain", "label": "Off-topic: the weather",
     "question": "What is the weather in Berlin?"},
]


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    narrate: bool = True


class NarrateRequest(BaseModel):
    ask_id: str = Field(max_length=32)


_PENDING: OrderedDict[str, dict] = OrderedDict()


class IngestRequest(BaseModel):
    platform: str = Field(max_length=16)
    records: list[dict] = Field(max_length=MAX_BATCH)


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


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def create_app() -> _BodyLimit:
    mcp_server = build_server(streamable_http_path="/")
    mcp_app = mcp_server.streamable_http_app()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        async with mcp_server.session_manager.run():
            yield

    app = FastAPI(title="social-signal-mcp", version=__version__, lifespan=lifespan)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__,
                "posts": STATE.store.stats()["posts"], "gateway": llm.configured()}

    @app.get("/examples")
    def examples() -> dict:
        return {"examples": EXAMPLES}

    @app.get("/ingest/stats")
    def ingest_stats() -> dict:
        return {**STATE.store.stats(), "burst_applied": STATE.burst_applied,
                "dead": list(STATE.store.dead)[-8:]}

    @app.post("/ingest")
    def ingest(req: IngestRequest) -> dict:
        try:
            return STATE.store.ingest(req.platform, req.records)
        except ValueError as exc:
            raise HTTPException(413, str(exc)) from exc

    @app.post("/ingest/burst")
    def ingest_burst() -> dict:
        res = STATE.store.ingest_mixed(corpus.burst())
        first = not STATE.burst_applied
        STATE.burst_applied = True
        return {**res, "first_time": first, "sent": len(corpus.burst())}

    @app.post("/reset")
    def reset() -> dict:
        STATE.reset()
        return {"reset": True, **STATE.store.stats()}

    @app.post("/ask")
    async def ask(req: AskRequest, request: Request) -> dict:
        result = await agent.run_tools(req.question, os.environ.get("SIGNALMCP_URL"))
        if req.narrate:
            return await agent.narrate(result, _visitor(request))
        ask_id = uuid.uuid4().hex[:16]
        _PENDING[ask_id] = result
        while len(_PENDING) > 50:
            _PENDING.popitem(last=False)
        return {**result, "ask_id": ask_id}

    @app.post("/narrate")
    async def narrate(req: NarrateRequest, request: Request) -> dict:
        result = _PENDING.pop(req.ask_id, None)
        if result is None:
            raise HTTPException(404, "unknown or expired ask_id")
        return await agent.narrate(result, _visitor(request))

    @app.get("/eval")
    def eval_report() -> dict:
        return evalrun.run()

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(_STATIC / "index.html")

    app.mount("/mcp", mcp_app)
    return _BodyLimit(app, MAX_BODY)


app = create_app()
