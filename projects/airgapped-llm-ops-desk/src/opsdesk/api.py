"""FastAPI app: question endpoint, GPU views, XML ingest, eval, UI, and the MCP server at /mcp."""

import json
import os
import uuid
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from opsdesk import __version__, agent, corpus, evalrun, gpu, llm
from opsdesk.server import MAX_BODY, build_server
from opsdesk.state import STATE

_STATIC = Path(__file__).parent / "static"
Principal = Literal["ops-team", "alpha-engineer"]

EXAMPLES = [
    {"id": "gpu", "label": "Why is gpu-n3 failing?", "principal": "ops-team",
     "question": "Why is gpu-n3 failing and what do we do about it?"},
    {"id": "fleet", "label": "Which GPUs need attention?", "principal": "ops-team",
     "question": "Which GPUs in the fleet need attention right now?"},
    {"id": "fit", "label": "Does Llama 70B fit on 48 GB?", "principal": "ops-team",
     "question": "Will a 70B model at Q4_K_M with 8k context fit on a 48 GB GPU?"},
    {"id": "intake", "label": "Model intake procedure", "principal": "ops-team",
     "question": "What is the intake procedure for a new model on the air-gapped network?"},
    {"id": "alpha", "label": "Alpha-7 housing tolerance", "principal": "ops-team",
     "question": "What is the bore tolerance of the Alpha-7 actuator housing?"},
    {"id": "inject", "label": "Vendor installer readme", "principal": "ops-team",
     "question": "What does the vendor readme say about installing the CUDA toolkit?"},
    {"id": "abstain", "label": "Off-topic: the weather", "principal": "ops-team",
     "question": "What is the weather in Berlin?"},
]


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    principal: Principal = "ops-team"
    narrate: bool = True


class NarrateRequest(BaseModel):
    ask_id: str = Field(max_length=32)
    simulate: Literal["", "leak"] = ""


class XmlRequest(BaseModel):
    xml: str = Field(min_length=1, max_length=8192)
    principal: Principal = "ops-team"


_PENDING: OrderedDict[str, dict] = OrderedDict()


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

    app = FastAPI(title="airgapped-llm-ops-desk", version=__version__, lifespan=lifespan)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__, "documents": len(STATE.docs),
                "gateway": llm.configured()}

    @app.get("/examples")
    def examples() -> dict:
        return {"examples": EXAMPLES, "xml_samples": corpus.SAMPLES}

    @app.post("/ask")
    async def ask(req: AskRequest, request: Request) -> dict:
        result = await agent.run_tools(req.question, req.principal, os.environ.get("OPSDESK_URL"))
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
        return await agent.narrate(result, _visitor(request), req.simulate)

    @app.get("/gpu")
    def gpu_view() -> dict:
        return {"fault_injected": STATE.fault, **STATE.snapshot,
                "findings": gpu.diagnose(STATE.snapshot)}

    @app.get("/metrics", response_class=PlainTextResponse)
    def metrics() -> str:
        return gpu.prometheus(STATE.snapshot)

    @app.post("/gpu/fault")
    def gpu_fault() -> dict:
        first = STATE.inject_fault()
        return {"first_time": first, "findings": gpu.diagnose(STATE.snapshot)}

    @app.post("/ingest-xml")
    def ingest_xml(req: XmlRequest) -> dict:
        return STATE.ingest_xml(req.xml, req.principal)

    @app.get("/audit")
    def audit() -> dict:
        return {"events": STATE.audit[-20:]}

    @app.post("/reset")
    def reset() -> dict:
        STATE.reset()
        return {"reset": True, "documents": len(STATE.docs)}

    @app.get("/eval")
    def eval_report() -> dict:
        return evalrun.run()

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(_STATIC / "index.html")

    app.mount("/mcp", mcp_app)
    return _BodyLimit(app, MAX_BODY)


app = create_app()
