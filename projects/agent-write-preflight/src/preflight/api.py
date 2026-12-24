"""The web app: the sample with its sandbox, the check of a visitor's own files, and the MCP endpoints."""
import json
import os
import threading
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from typing import Annotated

import httpx2
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.formparsers import MultiPartParser
from starlette.routing import Route

from . import conditions, exportxml, tools
from .agents import HANDED_OVER, WAITING, Run, act, choose
from .exportxml import ExportError
from .gate import ApprovalError
from .mcp_server import McpEndpoint, build_server
from .report import IGNORES, check
from .rules import READS
from .script import READS_IN_SCRIPTS
from .tools import ToolError
from .world import TASKS, World, Worlds, sample

MAX_BODY = exportxml.MAX_BYTES + tools.MAX_TOOLS_BYTES + 200_000
MultiPartParser.spool_max_size = MAX_BODY  # above this size an upload would go to a file on disk
SAMPLE_FILES = {"update-set.xml": "application/xml", "tools.json": "application/json",
                "ServerLifecycle.js": "text/javascript"}
worlds = Worlds()
checks = threading.BoundedSemaphore(2)


def nobody() -> tuple:
    return (lambda: []), lambda _name, _args: {
        "ok": False, "error": "no_sandbox", "message": "This sandbox is gone. Copy the address from the page again."}


def backend(gated: bool):
    def pick(request):
        world = worlds.by_key(request.query_params.get("sandbox", ""))
        return world.backend(gated) if world else nobody()
    return pick


gated_mcp = McpEndpoint(build_server("agent-write-preflight", backend(True)))
open_mcp = McpEndpoint(build_server("agent-write-preflight-open", backend(False)))


@asynccontextmanager
async def lifespan(_app):
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(gated_mcp.run())
        await stack.enter_async_context(open_mcp.run())
        yield


app = FastAPI(title="agent-write-preflight", lifespan=lifespan)
app.router.routes += [Route("/mcp", gated_mcp), Route("/mcp-open", open_mcp)]


class BodyLimit:
    """Refuses a large body while it arrives, whatever its headers say."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.inner(scope, receive, send)
        refusal = JSONResponse({"detail": f"The files are larger than {MAX_BODY // 1_000_000} MB together"}, 413)
        size = dict(scope["headers"]).get(b"content-length", b"0")
        if not size.isdigit() or int(size) > MAX_BODY:
            return await refusal(scope, receive, send)
        seen, started = 0, False

        async def counted():
            nonlocal seen
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > MAX_BODY:
                raise TooLarge
            return message

        async def noted(message):
            nonlocal started
            if seen > MAX_BODY and not started:
                return  # the app turned the stop into an error of its own
            started = True
            await send(message)
        try:
            await self.inner(scope, counted, noted)
        except TooLarge:
            pass
        if seen > MAX_BODY and not started:
            await refusal(scope, receive, send)


class TooLarge(Exception):
    pass


app.add_middleware(BodyLimit)


@app.exception_handler(ExportError)
@app.exception_handler(ToolError)
def unreadable(_request, error):
    return JSONResponse({"detail": str(error)}, 422)


def world_of(sandbox: str) -> World:
    world = worlds.get(sandbox)
    if not world:
        raise HTTPException(409, "This sandbox is gone. Press Reset sample data.")
    return world


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/info")
def info():
    return {"acting": choose().about, "limits": {"update_set_mb": exportxml.MAX_BYTES / 1e6,
                                                 "tools_mb": tools.MAX_TOOLS_BYTES / 1e6},
            "reads": {"records": list(READS.values()), "scripts": READS_IN_SCRIPTS, "operators": conditions.SUPPORTED,
                      "ignores": IGNORES}}


# --- the sample
@app.post("/api/sample/check")
def sample_check(x_sandbox: str = Header("")):
    world = worlds.get(x_sandbox) or worlds.new()
    return {"report": world.report, "state": world.state(), "scripts": list(world.scripts), "tasks": {
        name: [t["task"] for t in found] for name, found in TASKS.items()}}


@app.get("/api/sample/files/{name}")
def sample_file(name: str):
    if name not in SAMPLE_FILES:
        raise HTTPException(404, "No such file")
    return Response(sample(name), media_type=SAMPLE_FILES[name],
                    headers={"content-disposition": f'attachment; filename="{name}"'})


class Script(BaseModel):
    name: str = Field(pattern=r"^[A-Za-z_$][\w$]{0,79}$")
    script: str = Field(min_length=1, max_length=100_000)


@app.post("/api/sample/script")
def add_script(body: Script, x_sandbox: str = Header("")):
    world = world_of(x_sandbox)
    missing = {u["what"] for t in world.report["tools"] for u in t["unread"]}
    if body.name not in missing:
        raise HTTPException(422, f"No rule asks for a script include named {body.name}")
    with quiet(world):
        world.scripts[body.name] = body.script
        world.run = None
        world.rebuild()
        return {"report": world.report, "state": world.state()}


@app.post("/api/sample/reset")
def reset(x_sandbox: str = Header("")):
    world = worlds.get(x_sandbox) or worlds.new()
    with quiet(world):
        world.scripts.clear()
        world.run = None
        world.rebuild()
        return {"report": world.report, "state": world.state()}


@app.get("/api/sample/state")
def state(x_sandbox: str = Header("")):
    return world_of(x_sandbox).state()


class Start(BaseModel):
    tool: str
    task: int = 0
    gated: bool = False


@app.post("/api/sample/run")
async def run_agent(body: Start, x_sandbox: str = Header("")):
    """Every run starts from the sample records, so a second run can be compared with the first."""
    world = world_of(x_sandbox)
    tasks = TASKS.get(body.tool, [])
    if not 0 <= body.task < len(tasks):
        raise HTTPException(422, "No such task")
    with quiet(world):
        await run_in_threadpool(world.fresh)
        world.run = Run(body.tool, tasks[body.task], body.gated)
        async with mcp_client(world, body.gated) as client:
            await act(choose(), world.run, client)
        return await run_in_threadpool(world.state)


class Decision(BaseModel):
    approve: bool


@app.post("/api/sample/approvals/{approval_id}")
async def decide(approval_id: str, body: Decision, x_sandbox: str = Header("")):
    world = world_of(x_sandbox)
    with quiet(world):
        try:
            await run_in_threadpool(world.gate.decide, approval_id, body.approve)
        except ApprovalError as e:
            raise HTTPException(409, str(e)) from e
        run = world.run
        if run and run.status == WAITING:
            run.say("person", "Approved." if body.approve else "Declined.")
            if body.approve:
                async with mcp_client(world, run.gated) as client:
                    await act(choose(), run, client, resume=True)
            else:
                run.status = HANDED_OVER
        return await run_in_threadpool(world.state)


@app.post("/api/sample/link")
def link(x_sandbox: str = Header("")):
    world = world_of(x_sandbox)
    number = world.link_ticket()
    if not number:
        raise HTTPException(409, "No more tickets to link. Let the agent start again.")
    if world.run:
        world.run.say("person", f"Linked one more ticket: {number}.")
    return world.state()


class quiet:
    """One action at a time for each visitor."""

    def __init__(self, world: World):
        self.world = world

    def __enter__(self):
        if not self.world.busy.acquire(blocking=False):
            raise HTTPException(409, "The agent is still working. Wait a moment.")

    def __exit__(self, *_):
        self.world.busy.release()


@asynccontextmanager
async def mcp_client(world: World, gated: bool):
    """The sample agent speaks real MCP over HTTP to this same app, without leaving the process."""
    http = httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), timeout=60)
    url = f"http://localhost/{'mcp' if gated else 'mcp-open'}?sandbox={world.key}"
    async with http, Client(streamable_http_client(url, http_client=http)) as client:
        yield client


# --- a visitor's own files
@app.post("/api/check")
def check_upload(update_set: Annotated[UploadFile, File()], tool_list: Annotated[UploadFile, File()],
                 roles: Annotated[str, Form()] = "", scripts: Annotated[str, Form()] = "{}"):
    try:
        extra = json.loads(scripts)
        if not isinstance(extra, dict) or not all(isinstance(v, str) for v in extra.values()):
            raise ValueError
    except (ValueError, RecursionError) as e:
        raise HTTPException(422, "scripts must be an object of names and sources") from e
    names = [r.strip() for r in roles.split(",") if r.strip()][:50]
    if not checks.acquire(timeout=20):
        raise HTTPException(429, "Other checks are running. Try again in a moment.")
    try:
        return {"report": check(update_set.file.read(), tool_list.file.read(), names, extra)}
    finally:
        checks.release()


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
