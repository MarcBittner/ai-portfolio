import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import intake, report
from .planner import NotSolved
from .schema import Review

app = FastAPI(title="Model right-sizing review desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
SAMPLE = json.loads((Path(__file__).parent / "sample.json").read_text())
MAX_BODY = 400_000


class TeamRequest(BaseModel):
    text: str = Field(min_length=10, max_length=6000)


class Ask(BaseModel):
    review: Review
    product: str = Field(max_length=80)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Send the length of the file"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "The file is larger than 400 KB"}, 413)
    return await call_next(request)


LABELS = {"peak_rps": "requests a second at peak", "prompt": "typical prompt", "prompt_p95": "long prompt",
          "prefix": "shared start of every prompt", "output": "answer", "first_word_ms": "first word within",
          "gap_ms": "gap between words", "value_per_week": "value of one week"}
MUST = {"greater_than": ("above", "gt"), "greater_than_equal": ("at least", "ge"), "less_than": ("below", "lt"),
        "less_than_equal": ("at most", "le")}


def place(loc: tuple, body) -> str:
    """Where the fault is, by the name of the product or GPU and the label on the screen."""
    parts, at = [], body
    for x in loc:
        if x == "body":
            continue
        try:
            at = at[x]
        except (KeyError, IndexError, TypeError):
            at = None
        if isinstance(x, int):
            name = (at.get("name") or at.get("id")) if isinstance(at, dict) else None
            parts[-1:] = [str(name)[:80] if name else f"{parts[-1] if parts else 'entry'} {x + 1}"]
        elif x not in ("review", "traffic"):
            parts.append(LABELS.get(x, str(x).replace("_", " ")))
    if parts:
        parts[0] = parts[0][:1].upper() + parts[0][1:]
    return ", ".join(parts)


def words(e: dict) -> str:
    kind, limits = e["type"], e.get("ctx") or {}
    if kind in MUST:
        word, key = MUST[kind]
        return f"must be {word} {limits[key]:,.10g}"
    if kind in ("int_from_float", "int_parsing", "int_type"):
        return "must be a whole number"
    if kind in ("float_parsing", "float_type", "finite_number"):
        return "must be a number"
    if kind in ("model_attributes_type", "dict_type", "model_type"):
        return "this is not a review file" if e["loc"] == ("body",) else "has the wrong form"
    if kind == "missing":
        return "is missing"
    return e["msg"].removeprefix("Value error, ")


@app.exception_handler(RequestValidationError)
async def explain(_: Request, exc: RequestValidationError):
    def line(e: dict) -> str:
        where, text = place(e["loc"], exc.body), words(e)
        return f"{where}: {text}" if where else text[:1].upper() + text[1:]

    errors = exc.errors()
    return JSONResponse({"detail": "; ".join(line(e) for e in errors[:4])
                         + (f"; and {len(errors) - 4} more" if len(errors) > 4 else "")}, 422)


@app.exception_handler(NotSolved)
async def too_large(_: Request, exc: NotSolved):
    return JSONResponse({"detail": "This review is too large to solve exactly. Remove or hold some products."}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return SAMPLE


@app.post("/api/plan")
def plan(review: Review) -> dict:
    return report.build(review)


@app.post("/api/consequences")
def consequences(ask: Ask) -> list[dict]:
    if ask.product not in {p.id for p in ask.review.products}:
        raise HTTPException(404, "No such product in this review")
    return report.consequences(ask.review, ask.product)


@app.post("/api/record")
def record(review: Review) -> PlainTextResponse:
    return PlainTextResponse(report.record(review), media_type="text/markdown")


@app.post("/api/intake")
def read_request(body: TeamRequest) -> dict:
    return intake.read(body.text)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
