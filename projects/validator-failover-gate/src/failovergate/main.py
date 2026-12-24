"""HTTP API and page. The server keeps nothing: every request carries the whole evidence bundle."""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import samples
from .evidence import NAMES
from .gate import decide
from .rehearsal import rehearse
from .script import takeover

LIMIT = 300_000


class Artefact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    captured_at: str = Field(max_length=40)
    text: str = Field(max_length=100_000)


class Bundle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case: str = Field(default="", max_length=40)
    validator: str = Field(max_length=100)
    now: str = Field(max_length=40)
    artefacts: dict[str, Artefact] = Field(max_length=len(NAMES))


class BodyLimit:
    """Counts the bytes that arrive, so a missing or false content-length does not help."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        parts, size, more = [], 0, True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            parts.append(message.get("body", b""))
            size += len(parts[-1])
            more = message.get("more_body", False)
            if size > LIMIT:
                return await JSONResponse({"detail": f"The evidence is larger than {LIMIT // 1000} KB."}, 413)(scope, receive, send)
        body = b"".join(parts)
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return await self.app(scope, replay, send)


app = FastAPI(title="Validator failover gate")
app.add_middleware(BodyLimit)


@app.exception_handler(RequestValidationError)
async def refuse(_, exc: RequestValidationError) -> JSONResponse:
    e = exc.errors()[0]
    where = ".".join(str(x)[:40] for x in e["loc"][1:]) or "the request"
    text = f"{where} is longer than {e['ctx']['max_length']:,} characters" if e["type"] == "string_too_long" \
        else f"{where} is missing, unknown or of the wrong kind"
    return JSONResponse({"detail": f"This is not a readable evidence bundle: {text}."}, 422)


def answer(work, bundle: Bundle, status: int = 422):
    try:
        return work(bundle.model_dump())
    except ValueError as e:
        raise HTTPException(status, str(e)) from None


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/incidents")
def incidents() -> list[dict]:
    out = []
    for key, s in samples.INCIDENTS.items():
        d = decide(samples.incident(key))
        out.append({"case": key, "title": s["title"], "validator": s["validator"], "now": s["now"], "verdict": d["verdict"]})
    return out


@app.get("/api/incidents/{case}")
def incident(case: str) -> dict:
    if case not in samples.INCIDENTS:
        raise HTTPException(404, "No such incident")
    return samples.incident(case)


@app.post("/api/decide")
def post_decide(bundle: Bundle) -> dict:
    return answer(decide, bundle)


@app.post("/api/act/{action}")
def post_act(action: str, bundle: Bundle) -> dict:
    return answer(lambda b: samples.act(b, action), bundle, 409)


@app.post("/api/rehearse")
def post_rehearse(bundle: Bundle) -> dict:
    return answer(rehearse, bundle)


@app.post("/api/script", response_class=PlainTextResponse)
def post_script(bundle: Bundle) -> str:
    try:
        return answer(takeover, bundle)
    except PermissionError as e:
        raise HTTPException(409, str(e)) from None


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
