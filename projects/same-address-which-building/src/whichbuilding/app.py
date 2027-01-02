"""The page and its API. The button reaches the answer the same way any other caller does: through MCP."""

import contextlib
import json
from pathlib import Path

import jsonschema
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, Response
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import LATEST_PROTOCOL_VERSION
from pydantic import BaseModel, Field

from . import engine
from .gateway import MODELS
from .match import KINDS
from .server import OUTPUT_SCHEMA, QUESTION_KIND, TOOL, server

WEB = Path(__file__).parent / "web"
MAX_BODY = 20_000


class Ask(BaseModel):
    address: str = Field(max_length=80)
    bar: int


class ToolError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


async def ask_tool(address: str, bar: int) -> dict:
    async with create_connected_server_and_client_session(server) as client:
        result = await client.call_tool(TOOL, {"kind": QUESTION_KIND, "address": address, "bar": bar})
    if result.isError:
        raise ToolError(422, result.content[0].text)
    try:
        jsonschema.validate(result.structuredContent, OUTPUT_SCHEMA)
    except jsonschema.ValidationError as error:
        raise ToolError(409, "The answer did not fit the tool's schema, so it is not shown.") from error
    return result.structuredContent


class McpEndpoint:
    """/mcp for callers outside: stateless, so visitors share nothing."""

    manager: StreamableHTTPSessionManager | None = None

    async def __call__(self, scope, receive, send):
        length = dict(scope["headers"]).get(b"content-length")
        if scope["method"] == "POST" and (length is None or not length.isdigit() or int(length) > MAX_BODY):
            await Response("Request too large, or without a length.", status_code=413)(scope, receive, send)
            return
        if scope["method"] != "POST":
            await Response("Send a POST.", status_code=405)(scope, receive, send)
            return
        await self.manager.handle_request(scope, receive, send)


endpoint = McpEndpoint()


@contextlib.asynccontextmanager
async def lifespan(_app):
    endpoint.manager = StreamableHTTPSessionManager(
        server, stateless=True, json_response=True,
        security_settings=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    async with endpoint.manager.run():
        yield


app = FastAPI(title="Which records belong to this building?", lifespan=lifespan)
app.router.add_route("/mcp", endpoint, methods=["GET", "POST", "DELETE"])


@app.exception_handler(ToolError)
async def tool_error(_request, error: ToolError):
    return JSONResponse({"detail": error.message}, status_code=error.status)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(WEB / "index.html")


@app.get("/api/start")
def start():
    return {
        "questions": [{"address": a, "text": engine.BY_ADDRESS[a].text} for a in engine.PREPARED],
        "default": {"address": engine.DEFAULT, "bar": 5},
        "bars": list(engine.BARS),
        "protocol": LATEST_PROTOCOL_VERSION,
        "kinds": KINDS,
        "models": {size: m["label"] for size, m in MODELS.items()},
    }


@app.post("/api/answer")
async def answer(ask: Ask):
    return await ask_tool(ask.address, ask.bar)


@app.get("/api/trace")
async def trace(address: str, bar: int):
    got = await ask_tool(address[:80], bar)
    calls = []
    for row in got["how"]["rows"]:
        call = {k: v for k, v in row.items() if k not in ("model", "tokens_in", "tokens_out")}
        if row["model"]:
            call["gen_ai.request.model"] = row["model"]
            call["gen_ai.usage.input_tokens"] = row["tokens_in"]
            call["gen_ai.usage.output_tokens"] = row["tokens_out"]
        calls.append(call)
    body = {
        "question": got["question"], "bar": bar, "tool": TOOL, "mcp_protocol_version": LATEST_PROTOCOL_VERSION,
        "note": "Recorded answers of two Claude models. Tokens and cost are estimates, not measurements.",
        "cents": got["how"]["cents"], "calls": calls,
    }
    return Response(json.dumps(body, indent=2), media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="trace.json"'})


def main():
    import os

    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
