import os
import threading
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .config import parse_yaml, to_yaml
from .draft import draft, read_requirement
from .feeds import InputError, load_history
from .gate import Answer, judge, undo
from .pack import client_note, switch_on_files
from .plan import make_plan
from .replay import History
from .sample_data import sample
from .sqlgen import build_sql

MAX_BODY = 2_500_000
app = FastAPI(title="NAV check rehearsal", docs_url=None, redoc_url=None)
# Replays are short but use memory, so a small machine takes one at a time and the rest wait their turn.
_slots = threading.BoundedSemaphore(1)


class Files(BaseModel):
    nav: str
    benchmark: str
    distributions: str = ""
    errors: str = ""


class DraftRequest(BaseModel):
    requirement: str
    files: Files


class ReplayRequest(BaseModel):
    requirement: str
    check: str
    baseline: str
    files: Files
    budget: int = Field(ge=0, le=1000)
    answers: dict[str, Answer] = Field(default_factory=dict, max_length=20)


@app.middleware("http")
async def limits(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY or
                                     "chunked" in request.headers.get("transfer-encoding", "")):
        return JSONResponse({"error": "That is more data than this demo takes."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.exception_handler(InputError)
async def refused(_: Request, e: InputError):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def malformed(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    if "budget" in first["loc"]:
        return JSONResponse({"error": "The false alarm limit must be a whole number from 0 to 1000."}, 422)
    return JSONResponse({"error": f"The request is not complete: {'.'.join(map(str, first['loc'][1:]))}."}, 422)


@contextmanager
def opened(files: Files):
    with _slots:
        h = History(load_history(**files.model_dump()))
        try:
            yield h
        finally:
            h.close()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return sample()


@app.post("/api/draft")
def post_draft(body: DraftRequest, request: Request):
    classes = sorted({r[2] for r in load_history(**body.files.model_dump()).nav})
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:60]
    d = draft(body.requirement, classes, visitor)
    return {"check": to_yaml(d.config), "origins": d.origins, "unread": d.unread, "source": d.source, "note": d.note,
            "differs": d.differs}


@app.post("/api/replay")
def post_replay(body: ReplayRequest):
    config, baseline = parse_yaml(body.check), parse_yaml(body.baseline)
    declined = {p for p, a in body.answers.items() if a.answer == "declined"}
    with opened(body.files) as h:
        run = h.replay(config)
        gate = judge(h, config, baseline, body.answers, body.budget)
        plan = make_plan(h, config, body.budget, declined)
        for q in gate.questions:
            if q["status"] != "left out":
                q["check_without"] = to_yaml(undo(config, baseline, q["path"]))
        return {
            "check": to_yaml(config), "sql": build_sql(config), "rows": run.rows, "counts": run.counts,
            "warnings": h.files.warnings, "gate": gate.__dict__,
            "plan": {"steps": [{**s, "check": to_yaml(config.with_value(s["path"], s["value"]))} for s in plan.steps],
                     "notes": plan.notes, "check": to_yaml(plan.config)},
        }


@app.post("/api/pack")
def post_pack(body: ReplayRequest):
    """Everything is worked out again here, so a page cannot claim a verdict that the replay does not give."""
    config, baseline = parse_yaml(body.check), parse_yaml(body.baseline)
    with opened(body.files) as h:
        run = h.replay(config)
        gate = judge(h, config, baseline, body.answers, body.budget)
        try:
            unread = read_requirement(body.requirement, h.classes).unread
        except InputError:
            unread = []
        files = {"client-note.md": client_note(gate, run, unread, body.budget)}
        if gate.verdict != "not ready":
            files |= switch_on_files(config, gate, run, body.files.model_dump(), body.budget)
        return {"verdict": gate.verdict, "files": files}


WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


@app.get("/{path:path}")
def page(path: str):
    if path.startswith("api/"):
        return JSONResponse({"error": "There is nothing at this address."}, 404)
    target = (WEB / path).resolve()
    if path and target.is_file() and target.is_relative_to(WEB.resolve()):
        cache = "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
        return FileResponse(target, headers={"cache-control": cache})
    if path and "." in path:
        return JSONResponse({"error": "There is nothing at this address."}, 404, {"cache-control": "private, no-store"})
    if not (WEB / "index.html").is_file():
        return JSONResponse({"error": "The page is not built. Run npm run build in web."}, 404)
    return FileResponse(WEB / "index.html", headers={"cache-control": "no-cache"})
