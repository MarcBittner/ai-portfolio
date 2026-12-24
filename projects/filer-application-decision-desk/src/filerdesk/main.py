import json
import os
import re
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

import jwt
from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints, field_validator

from .auth import Tokens
from .desk import INFRA, Desk, Problem

MAX_BODY = 64 * 1024
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120, pattern=r"[^\W_]")]
Text = Annotated[str, StringConstraints(min_length=1, max_length=20_000)]


class Form(BaseModel):
    entity: Name
    signer: Name
    tax_number: Annotated[str, StringConstraints(strip_whitespace=True)]

    @field_validator("tax_number")
    @classmethod
    def nine_digits(cls, value):
        if not re.fullmatch(r"[0-9]{2}-?[0-9]{7}", value):
            raise ValueError("The tax number needs nine digits, for example 84-2917365.")
        digits = value.replace("-", "")
        return f"{digits[:2]}-{digits[2:]}"


class Submission(BaseModel):
    form: Form
    document: Text


class Replacement(BaseModel):
    form: Form | None = None
    document: Text


class Decision(BaseModel):
    token: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    choice: Literal["APPROVE", "RETURN"]
    note: Annotated[str, StringConstraints(max_length=1000)] = ""


class Visitor(BaseModel):
    role: Literal["filer", "examiner-a", "examiner-b", "support"]
    room: Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{16,40}$")]


class Break(BaseModel):
    kind: Literal["replace", "answer_lost", "storage_down", "overreach"]


class Tamper(BaseModel):
    what: Literal["audit", "document"]


tokens = Tokens()


@asynccontextmanager
async def lifespan(app: FastAPI):
    folder = Path(os.environ.get("TMPDIR") or tempfile.gettempdir())
    app.state.desk = Desk(folder / "filerdesk.db")
    yield


app = FastAPI(title="Filer application decision desk", lifespan=lifespan, docs_url=None, redoc_url=None)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method in ("POST", "PUT"):
        size = 0
        chunks = []
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_BODY:
                return JSONResponse({"detail": "This is longer than 64 KB. Nothing was saved."}, 413)
            chunks.append(chunk)
        request._body = b"".join(chunks)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/v1/") else "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'"
    return response


@app.exception_handler(Problem)
async def problem(_: Request, e: Problem):
    return JSONResponse({"detail": str(e), **e.extra}, e.status)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    names = {
        "entity": "Applicant",
        "signer": "Person signing",
        "tax_number": "Tax number",
        "document": "Document",
        "note": "Note",
    }
    said = []
    for error in e.errors():
        name, limits = names.get(str(error["loc"][-1]), "The request"), error.get("ctx", {})
        plain = {
            "value_error": error["msg"].removeprefix("Value error, "),
            "missing": f"{name} is missing a part." if name == "The request" else f"{name} is missing.",
            "json_invalid": "The request is not valid JSON.",
            "string_pattern_mismatch": "The room is not valid."
            if name == "The request"
            else f"{name} needs at least one letter or digit.",
            "string_too_long": f"{name} can have at most {limits.get('max_length')} characters.",
            "string_too_short": f"{name} is empty." if name == "Document" else f"{name} needs at least 2 characters.",
        }
        said.append(plain.get(error["type"], f"{name}: {error['msg']}."))
    return JSONResponse({"detail": " ".join(said)}, 422)


@app.exception_handler(Exception)
async def broken(_: Request, e: Exception):
    return JSONResponse({"detail": "The desk could not do this. Try again in a moment."}, 500)


class Caller:
    def __init__(self, role: str, room: str, scopes: set[str]):
        self.role, self.room, self.scopes = role, room, scopes


def caller(request: Request, authorization: Annotated[str, Header()] = "") -> Caller:
    try:
        claims = tokens.read(authorization.removeprefix("Bearer "))
    except jwt.InvalidTokenError:
        raise Problem(401, "This access token is missing, expired or not from this desk.") from None
    request.app.state.desk.enter(claims["room"])
    return Caller(claims["sub"], claims["room"], set(claims["scope"].split()))


def needs(scope: str):
    def check(who: Annotated[Caller, Depends(caller)]) -> Caller:
        if scope not in who.scopes:
            raise Problem(403, f"This needs the scope {scope}. Your token has: {', '.join(sorted(who.scopes))}.")
        return who

    return Depends(check)


Reader = Annotated[Caller, needs("applications:read")]


def desk(request: Request) -> Desk:
    return request.app.state.desk


DeskDep = Annotated[Desk, Depends(desk)]


@app.get("/health")
def health(d: DeskDep):
    with d.store.read() as db:
        db.execute("select 1")
    return {"status": "ok"}


@app.post("/v1/token")
def token(visitor: Visitor):
    """Hands a token to anybody who asks for a role. A real desk would leave this to its identity provider."""
    return {"access_token": tokens.issue(visitor.role, visitor.room), "token_type": "Bearer"}


@app.get("/v1/applications")
def queue(who: Reader, d: DeskDep):
    return d.queue(who.room)


@app.get("/v1/applications/{number}")
def detail(number: str, who: Reader, d: DeskDep):
    return d.detail(who.room, number, "applications:decide" in who.scopes)


@app.post("/v1/applications", status_code=201)
def submit(
    body: Submission,
    who: Annotated[Caller, needs("applications:submit")],
    d: DeskDep,
    idempotency_key: Annotated[str, Header(min_length=8, max_length=80)],
):
    return {"number": d.submit(who.room, who.role, idempotency_key, body.form.model_dump(), body.document)}


@app.put("/v1/applications/{number}/document")
def replace(number: str, body: Replacement, who: Annotated[Caller, needs("applications:submit")], d: DeskDep):
    form = body.form.model_dump() if body.form else None
    return {"number": d.replace(who.room, who.role, number, form, body.document)}


@app.post("/v1/applications/{number}/decision")
def decide(number: str, body: Decision, who: Annotated[Caller, needs("applications:decide")], d: DeskDep):
    return {"number": d.decide(who.room, who.role, number, body.token, body.choice, body.note)}


@app.post("/v1/applications/{number}/redrive")
def redrive(number: str, who: Annotated[Caller, needs("runs:redrive")], d: DeskDep):
    return {"number": d.redrive(who.room, who.role, number)}


@app.get("/v1/audit/verify")
def verify(who: Annotated[Caller, needs("audit:verify")], d: DeskDep):
    return d.verify(who.room)


@app.get("/v1/pipeline")
def pipeline(d: DeskDep):
    return {
        "definition": json.loads((INFRA / "state-machine.asl.json").read_text()),
        "policies": d.policies.table(),
    }


@app.post("/v1/demo/applications/{number}/break")
def break_it(number: str, body: Break, who: Reader, d: DeskDep):
    d.break_it(who.room, number, body.kind)
    return {"number": number, "version": d.version(who.room, number)}


@app.post("/v1/demo/tamper")
def tamper(body: Tamper, who: Reader, d: DeskDep):
    return {"done": d.tamper(who.room, body.what)}


@app.post("/v1/demo/reset")
def reset(who: Reader, d: DeskDep):
    d.reset(who.room)
    return {"done": True}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True))
