"""The web server. It keeps nothing: each request carries the text and the person's choices."""

from contextlib import asynccontextmanager
from importlib.resources import files
from typing import Annotated

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from . import mask
from .reply import answer
from .score import test_set_score

STATIC = files("mailmask").joinpath("static")
Word = Annotated[str, StringConstraints(max_length=60)]


class Mail(BaseModel):
    text: str = Field(max_length=mask.LIMIT)
    hide: list[Word] = Field(default_factory=list, max_length=50)
    keep: list[Word] = Field(default_factory=list, max_length=50)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Load the language model and count the test mails before the first visitor waits for them.
    test_set_score()
    yield


app = FastAPI(title="Teacher mail name mask", lifespan=lifespan, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'self' https:"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(str(STATIC.joinpath("index.html")))


@app.get("/api/samples")
def samples():
    import json

    data = json.loads(files("mailmask").joinpath("data/samples.json").read_text(encoding="utf-8"))
    return [{"id": s["id"], "title": s["title"], "text": s["text"]} for s in data]


@app.get("/api/score")
def score():
    return test_set_score()


def _ai_view(got: mask.Checked) -> list[dict]:
    """The replaced text in pieces, so the page can mark tags and doubtful words."""
    marks = [(s.start, s.end, {"kind": "tag", "text": s.tag}) for s in got.spans]
    marks += [(d["start"], d["end"], {"kind": "doubt", "text": d["word"]}) for d in got.doubts]
    parts, last = [], 0
    for start, end, part in sorted(marks, key=lambda m: m[0]):
        parts.append({"kind": "text", "text": got.text[last:start]})
        parts.append(part)
        last = end
    parts.append({"kind": "text", "text": got.text[last:]})
    return parts


@app.post("/api/check")
def check(mail: Mail):
    if not mail.text.strip():
        return {"status": "empty", "ai": [], "tags": [], "doubts": [], "reply": None,
                "why_no_reply": "The mail is empty."}
    got = mask.check(mail.text, keep=mail.keep, hide=mail.hide)
    reply = answer(got)
    why = None
    if got.status == "held":
        why = "Held: nothing goes to an AI until a person has looked at the marked words."
    elif reply is None:
        why = (
            "No reply is shown. The replies here were recorded once, for the replaced text of the four"
            " samples, and this page sends your text to no AI model."
        )
    return {
        "status": got.status,
        "ai": _ai_view(got),
        "tags": [{"tag": t, "value": v} for t, v in got.tags.items()],
        "doubts": [{"word": d["word"], "why": d["why"]} for d in got.doubts],
        "reply": reply,
        "why_no_reply": why,
    }
