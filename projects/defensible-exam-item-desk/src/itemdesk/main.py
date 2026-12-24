"""Stateless by design: the browser holds the batch and the decisions and sends them with each request."""
import os
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, form, items
from .calc import written
from .items import InputError, Report

app = FastAPI(title="Defensible exam item desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
SAMPLE = Path(__file__).parent / "sample"
MAX_BODY = 400_000

SETS = {
    "green-belt": {"name": "Lean Six Sigma Green Belt", "file": "green-belt.txt", "hours": 1.5,
                   "need": {"Define": 3, "Measure": 5, "Analyze": 3, "Improve": 2, "Control": 4}, "least": {"Apply": 8, "Analyze": 2},
                   "terms": "mistake-proofing, not fool-proofing\nnon-value-added, not non value adding\ncenter line, not average line"},
    "devops": {"name": "DevOps Essentials", "file": "devops.txt", "hours": 1,
               "need": {"Flow": 2, "Feedback": 2, "Reliability": 2, "Culture": 1}, "least": {"Apply": 3},
               "terms": "post-incident review, not post-mortem\ntrunk-based development, not trunk based coding"},
}


class Batch(BaseModel):
    text: str = Field(max_length=200_000)
    terms: str = Field(default="", max_length=5_000)


class Check(Batch):
    need: dict[str, int] = Field(max_length=15)
    least: dict[str, int] = Field(default_factory=dict)
    minutes: dict[str, int] = Field(default_factory=dict)
    hours: float = Field(ge=0, le=1000, allow_inf_nan=False)
    confirmed: dict[str, str] = Field(default_factory=dict)
    out: list[str] = Field(default_factory=list, max_length=200)


class Repair(BaseModel):
    item: str = Field(max_length=10_000)
    terms: str = Field(default="", max_length=5_000)
    model: bool = True


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is more than this demo takes: 400 KB."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


def client_message(first: dict) -> str:
    """The first thing wrong with a request, in words."""
    where = " ".join(str(p) for p in first["loc"][1:]) or "request"
    if first["type"].endswith("too_long"):
        return f"The part '{where}' is too long. The limit is {first['ctx']['max_length']:,}."
    return f"The part '{where}' cannot be used: {first['msg']}."


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    return JSONResponse({"detail": client_message(e.errors()[0])}, 422)


@app.exception_handler(InputError)
async def unusable(_: Request, e: InputError):
    return JSONResponse({"detail": f"{e}."}, 422)


def show(r: Report) -> dict:
    w = r.worked
    like = r.item.answer
    return {
        "id": r.item.id, "domain": r.item.domain, "level": r.item.level, "ref": r.item.ref, "stem": r.item.stem, "options": r.item.options,
        "key": r.item.key, "text": r.item.text(), "state": r.state, "counts_as": r.counts_as, "notes": r.notes,
        "findings": [asdict(f) for f in r.findings], "brief": items.brief(r),
        "worked": None if not w else {
            "title": w.title, "sure": bool(w.right) and not w.unused, "values": [[k, v] for k, v in w.values.items()],
            "right": [{"value": written(x.value, like, w.unit), "name": x.name} for x in w.right]},
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {"minutes": form.DEFAULT_MINUTES, "levels": items.LEVELS, "model": bool(os.environ.get("LLM_GATEWAY_URL")),
            "sets": [{"id": k, **{x: y for x, y in v.items() if x != "file"}, "text": (SAMPLE / v["file"]).read_text()} for k, v in SETS.items()]}


@app.post("/api/check")
def run(body: Check) -> dict:
    batch, terms = items.parse(body.text), items.terms_of(body.terms)
    need = {k.strip(): v for k, v in body.need.items() if k.strip()}
    minutes = form.DEFAULT_MINUTES | {k: v for k, v in body.minutes.items() if k in form.DEFAULT_MINUTES}
    least = {k: v for k, v in body.least.items() if k in items.LEVELS and v}
    if any(not 0 <= v <= 200 for v in [*need.values(), *least.values()]) or any(not 0 <= v <= 10_000 for v in minutes.values()):
        raise InputError("Blueprint numbers go from 0 to 200, minutes from 0 to 10,000")
    reports = [items.check(i, terms) for i in batch]
    for r in reports:
        # A confirmation holds for the exact text a person read. Any later edit takes it away.
        if r.state == "confirm" and body.confirmed.get(r.item.id) == r.item.text():
            r.state = "clean"
    pairs = items.enemies(batch)
    return {"items": [show(r) for r in reports], "pairs": pairs, "plan": form.plan(reports, pairs, need, least, minutes, body.hours, set(body.out))}


@app.post("/api/repair")
def mend(body: Repair) -> dict:
    batch, terms = items.parse(body.item), items.terms_of(body.terms)
    if len(batch) != 1:
        raise InputError("Send one item at a time")
    got = ai.draft(batch[0], terms, body.model)
    return got | {"item": show(items.check(got["item"], terms)), "changed": got["item"] != batch[0]}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
