import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from . import advice, inventory, memo, sample, usage
from .model import PlanError, Workspace

MAX_BODY = 2_000_000

app = FastAPI(title="Two companies, one IT")


class BodyLimit:
    """Counts the bytes that arrive, because a length header can be missing or wrong."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        chunks, size, more = [], 0, True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            size += len(message.get("body", b""))
            if size > MAX_BODY:
                too_big = JSONResponse({"detail": "That is more than 2 MB. Send a shorter export."}, 413)
                return await too_big(scope, receive, send)
            chunks.append(message.get("body", b""))
            more = message.get("more_body", False)
        body, sent = b"".join(chunks), False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}

        return await self.app(scope, replay, send)


app.add_middleware(BodyLimit)


class One(BaseModel):
    workspace: Workspace


class OneSystem(One):
    system: str = Field(max_length=40)


class Pasted(One):
    text: str


class MemoFor(One):
    reader: Literal["executive", "auditor"] = "executive"


@app.exception_handler(PlanError)
def plan_error(_: Request, e: PlanError):
    return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(RequestValidationError)
@app.exception_handler(ValidationError)
def invalid(_: Request, e: RequestValidationError | ValidationError):
    parts = []
    for x in e.errors()[:4]:
        where = [str(p) for p in x["loc"] if p not in ("body", "workspace")]
        message = x["msg"].removeprefix("Value error, ")
        parts.append(f"{' '.join(where).replace('_', ' ')}: {message}" if where else message)
    return JSONResponse({"detail": "; ".join(parts)}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return sample.workspace()


@app.post("/api/sample/sign-ins", response_class=PlainTextResponse)
def sample_sign_ins(body: One):
    return sample.sign_in_csv(sample.workspace(body.workspace.as_of))


@app.post("/api/plan")
def plan(body: One):
    return advice.overview(body.workspace)


@app.post("/api/ways-out")
def ways_out(body: OneSystem):
    return advice.ways_out(body.workspace, body.system)


@app.post("/api/switch-off")
def switch_off(body: OneSystem):
    out = advice.switch_off(body.workspace, body.system)
    return out if out["allowed"] else JSONResponse({"detail": " ".join(out["reasons"]), **out}, 409)


@app.post("/api/sign-ins")
def sign_ins(body: Pasted):
    found, problems = usage.read(body.workspace, body.text)
    return {"sign_ins": found, "problems": problems[:20], "skipped": len(problems)}


@app.post("/api/inventory")
def read_inventory(body: Pasted):
    return inventory.read(body.workspace, body.text)


@app.post("/api/inventory/csv", response_class=PlainTextResponse)
def write_inventory(body: One):
    return inventory.write(body.workspace)


@app.post("/api/memo")
def write_memo(body: MemoFor):
    return memo.write(body.workspace, body.reader)


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
