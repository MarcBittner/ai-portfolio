"""The web service. No sign-in: a random id from the page keeps one visitor's record apart from another's."""
import json
import os
import secrets
import tempfile
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import live, prices, reader, sim
from .binding import Desk
from .data import conversations, scenarios
from .decide import CHECKS
from .store import Store

WEB = Path(__file__).parent / "web"
BODY_LIMIT = 4096

store = Store(Path(os.environ.get("DATA_DIR") or tempfile.mkdtemp(prefix="liveyes-")))
desk = Desk()
door = live.door()
app = FastAPI(title="Agent payment live consent", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > BODY_LIMIT:
            return JSONResponse({"detail": "Request body too large."}, status_code=413)
    response = await call_next(request)
    response.headers["x-content-type-options"] = "nosniff"
    response.headers["content-security-policy"] = "default-src 'self'; frame-ancestors *"
    return response


def visitor(x_visitor: Annotated[str, Header(pattern="^[0-9a-f]{32}$")]) -> str:
    return x_visitor


Visitor = Annotated[str, Depends(visitor)]


class Run(BaseModel):
    request: str = Field(max_length=20)


class Load(BaseModel):
    level: Literal[50, 300, 1000, 2000]


class Change(BaseModel):
    line: int = Field(ge=1)
    amount: str = Field(max_length=12, pattern=r"^\d{1,3}(,?\d{3})*(\.\d{1,2})?$")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(WEB / "index.html")


@app.get("/static/{name}")
def static(name: str):
    if name not in ("app.js", "style.css"):
        raise HTTPException(404)
    return FileResponse(WEB / name)


@app.get("/api/setup")
def setup():
    return {
        "requests": [{"id": r["id"], "title": scenarios()["requests"][r["id"]]["title"],
                      "sentence": live.sentence(r)} for r in conversations()["requests"]],
        "checks": [{"id": i, "label": label} for i, label in CHECKS],
        "levels": sim.LEVELS, "score": reader.score(),
        "prices": {"server_hour": prices.SERVER_USD_PER_HOUR, "media_minute": prices.MEDIA_USD_PER_MINUTE,
                   "talk_seconds": prices.TALK_SECONDS, "tokens_in": prices.TOKENS_IN,
                   "tokens_out": prices.TOKENS_OUT, "mtok_in": prices.MODEL_USD_PER_MTOK_IN,
                   "mtok_out": prices.MODEL_USD_PER_MTOK_OUT},
    }


@app.post("/api/live")
async def run_live(body: Run, who: Visitor):
    chosen = next((r for r in conversations()["requests"] if r["id"] == body.request), None)
    if not chosen:
        raise HTTPException(422, "Unknown request.")
    seat = secrets.token_hex(8)
    if door.arrive(seat, 0)[0] != "started":
        raise HTTPException(429, "Every place is taken. Try again in a few seconds.", headers={"retry-after": "5"})
    door.arrivals.clear()  # the running service does not scale, so it keeps no arrival history
    at_door = door

    async def events():
        try:
            async for event in live.run_session(store, desk, who, chosen):
                yield f"data: {json.dumps(event)}\n\n"
        finally:
            at_door.finish(seat, 0)

    return StreamingResponse(events(), media_type="text/event-stream", headers={"cache-control": "no-store"})


@app.get("/api/record")
async def get_record(who: Visitor):
    return store.view(who)


@app.post("/api/tamper")
async def tamper(body: Change, who: Visitor):
    view = store.view(who)
    if body.line >= view["size"]:
        raise HTTPException(422, "Choose an older line.")
    if float(body.amount.replace(",", "")) == float(view["lines"][body.line - 1]["amount"].replace(",", "")):
        raise HTTPException(409, "That is the amount already in the line. Type a different one.")
    return store.tamper(who, body.line, body.amount)


@app.post("/api/reset")
async def reset(who: Visitor):
    store.reset(who)
    return store.view(who)


@app.post("/api/load")
def load(body: Load):
    return sim.run(body.level)
