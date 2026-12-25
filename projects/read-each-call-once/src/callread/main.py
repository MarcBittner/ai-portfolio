import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import desk, model
from .reading import MAX_CHARS, BadCall, Fact, by_phrases, lines_of, verified
from .rules import MAX_LENGTH, BadRule, answer, parse

app = FastAPI(title="Read each call once", docs_url=None, redoc_url=None, openapi_url=None)
cap = model.DayCap(int(os.environ.get("LLM_DAY_CAP", "300")))
MAX_BODY = 1_000_000


@app.middleware("http")
async def guard(request: Request, call_next):
    size = 0
    if "content-length" in request.headers:
        size = int(request.headers["content-length"])
    elif request.method == "POST":
        body = bytearray()
        async for part in request.stream():
            body += part
            if len(body) > MAX_BODY:
                break
        size, request._body = len(body), bytes(body)
    if size > MAX_BODY:
        return JSONResponse({"detail": "That is over 1 MB. Send less text."}, 413)
    reply = await call_next(request)
    if request.url.path.startswith("/api/"):
        reply.headers["Cache-Control"] = "private, no-store"
    return reply


@app.exception_handler(BadRule)
@app.exception_handler(BadCall)
async def bad_input(_, error):
    return JSONResponse({"detail": str(error)}, 422)


@app.exception_handler(desk.Refused)
async def refused(_, error):
    return JSONResponse({"detail": str(error)}, 409)


# The innermost part of the request comes first, because an error inside a fact also names the version around it.
PLAIN = [
    ("says", "A fact needs 1 to 15 phrases that mean yes, one a line, each with 3 to 60 characters."),
    ("unless", "A fact may have up to 15 exceptions, one a line, each with 3 to 60 characters."),
    ("question", "What the model is asked needs 5 to 300 characters."),
    ("rule", f"A rule may have {MAX_LENGTH} characters."),
    ("name", "A feature needs a name with 1 to 40 characters."),
    ("features", "The desk holds at most 6 new features. Remove one first."),
    ("text", f"That call is over {MAX_CHARS:,} characters. Paste a shorter part of it."),
]
UNREADABLE = "The desk cannot read what this page sent. Press “Reset sample data” and try again."


@app.exception_handler(RequestValidationError)
async def bad_request(_, error: RequestValidationError):
    where = error.errors()[0]["loc"]
    return JSONResponse({"detail": next((told for part, told in PLAIN if part in where), UNREADABLE)}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/desk")
def view(state: desk.State):
    return desk.desk(state)


@app.post("/api/release")
def release(state: desk.State):
    after = desk.release(state)
    return {"state": after, "desk": desk.desk(after)}


@app.post("/api/contract")
def contract(state: desk.State):
    return desk.contract(state)


class OneCall(BaseModel):
    facts: list[Fact] = Field(max_length=20)
    text: str = Field(default="", max_length=20_000)
    sample: int | None = None
    features: list[desk.Feature] = Field(default=[], max_length=6)


@app.post("/api/read")
async def read(one: OneCall):
    """Reads one call with the connected model, else by phrases. The reply says which."""
    desk.check_facts(one.facts)
    if one.sample is not None:
        lines = next((c.lines for c in desk.calls() if c.id == one.sample), None)
        if lines is None:
            raise BadCall("There is no sample call with that number.")
    else:
        lines = lines_of(one.text)
    rules = [(t["id"], parse(t["rule"], set(desk.names()))) for t in desk.consumers(desk.State(features=one.features))]
    why, got = "No model is connected, so the listed phrases read it.", None
    if model.configured():
        if not cap.take():
            why = "Today’s model calls are used up, so the listed phrases read it."
        else:
            try:
                got, why = verified(await model.ask(lines, one.facts), lines, one.facts), "The connected model read it. Code checked every quote."
            except model.Unavailable:
                why = "The connected model did not answer, so the listed phrases read it."
    got = got or by_phrases(lines, one.facts)
    return {"read": got, "lines": lines, "why": why, "answers": {i: answer(r, desk.values(got)) for i, r in rules}}


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
