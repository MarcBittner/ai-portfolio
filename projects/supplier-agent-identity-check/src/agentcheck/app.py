"""One REST address and one MCP tool, both running the same check."""

import json
import pathlib
import threading
from contextlib import asynccontextmanager
from dataclasses import asdict
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, ConfigDict

from . import count
from .run import run
from .spec import FAULTS
from .world import Keeper

Word = Literal["nothing", "entry_changed", "signature_missing", "card_expired", "unknown_authority",
               "second_card", "description_changed", "unknown_buyer"]
COMPARISON = ("An ordinary secure connection would have sent this order. The announced card did not match, "
              "so ours did not.")
MAX_BODY = 16384
PAGE = pathlib.Path(__file__).parent / "static" / "index.html"

slots = threading.BoundedSemaphore(4)
keeper = None
tally = {"status": "running", "done": 0}
stop = threading.Event()


class Busy(Exception):
    pass


class _Stopped(Exception):
    pass


def check_once(word):
    if not slots.acquire(timeout=8):
        raise Busy
    try:
        outcome = run(keeper.current(), FAULTS[word], compare_ordinary=word == "second_card")
    finally:
        slots.release()
    return {
        "broken": word,
        "verdict": outcome.verdict,
        "stopped_at": outcome.stopped_at,
        "headline": outcome.headline,
        "checks": [asdict(c) for c in outcome.checks],
        "orders_received": outcome.orders_received,
        # Said only when the ordinary client really did get the order through.
        "comparison": COMPARISON if outcome.stopped_at == 3 and outcome.ordinary_orders_received else None,
    }


def _count():
    def pause():
        if stop.is_set():
            raise _Stopped
        tally["done"] += 1

    try:
        report = count.run_all(pause=pause)
        tally.update(report, status="done")
    except _Stopped:
        pass
    except Exception:
        tally.update(status="failed")
        raise


mcp = MCPServer("supplier-agent-identity-check")


@mcp.tool()
def check_supplier_agent(broken: Word = "nothing") -> dict[str, Any]:
    """Ask before calling: is the supplier's agent really the supplier's? Runs the four checks in this demo's
    own made-up setup, with one thing broken on purpose, and sends the order only if all four pass."""
    return check_once(broken)


# No sign-in and no credentials here, so the protection meant for servers on a developer's machine is off.
mcp_app = mcp.streamable_http_app(
    stateless_http=True, json_response=True, max_request_body_size=MAX_BODY,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))


@asynccontextmanager
async def lifespan(_):
    global keeper
    keeper = Keeper()
    stop.clear()
    tally.update(status="running", done=0)
    counting = threading.Thread(target=_count, daemon=True)
    counting.start()
    async with mcp.session_manager.run():
        yield
    stop.set()
    counting.join(timeout=10)


app = FastAPI(title="Supplier agent identity check", lifespan=lifespan, docs_url=None, redoc_url=None)


class CheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    broken: Word

    @classmethod
    def from_body(cls, body):
        if set(body) != {"break"}:
            raise ValueError
        return cls(broken=body["break"])


@app.get("/")
def page():
    return FileResponse(PAGE, headers={"Cache-Control": "no-cache"})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/check")
async def api_check(request: Request):
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > 200:
            raise HTTPException(422, "Send one of the eight words, nothing else.")
    try:
        body = json.loads(bytes(raw))
        word = CheckRequest.from_body(body).broken
    except (ValueError, TypeError):
        raise HTTPException(422, "Send one of the eight words, nothing else.") from None
    try:
        return await run_in_threadpool(check_once, word)
    except Busy:
        return JSONResponse({"detail": "Four checks are already running."}, status_code=429)


@app.get("/api/count")
def api_count():
    return dict(tally)


app.mount("/", mcp_app)
