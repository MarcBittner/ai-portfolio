import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, ValidationError

from . import engine
from .model import Case, Doc, Strict
from .sample import DOCS

DAMAGED = "This saved handover does not fit together any more. Press Reset sample data."
app = FastAPI(title="Deal handover")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 1_500_000


class Start(Strict):
    id: str = Field(min_length=1, max_length=40, pattern=r"^[\w-]+$")
    docs: list[Doc] | None = Field(default=None, min_length=1, max_length=6)


class Do(Strict):
    case: Case
    action: str = Field(max_length=20)
    args: dict[str, str | int] = Field(default={}, max_length=4)


@app.exception_handler(RequestValidationError)
def not_valid(request: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    if "case" in first["loc"] or request.url.path == "/api/view":
        return JSONResponse({"detail": DAMAGED}, 422)
    where = " ".join(str(x + 1) if isinstance(x, int) else str(x) for x in first["loc"] if x not in ("body", "case"))
    return JSONResponse({"detail": f"{where}: {first['msg']}."}, 422)


@app.exception_handler(engine.Refused)
def refused(_: Request, e: engine.Refused) -> JSONResponse:
    return JSONResponse({"detail": f"{e}."}, 409)


@app.middleware("http")
async def small_bodies(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY or "transfer-encoding" in request.headers):
        return JSONResponse({"detail": "That is more than this page accepts: 6 papers of 12,000 characters."}, 413)
    return await call_next(request)


def answer(case: Case) -> dict:
    return {"case": case.model_dump(), "view": {**engine.view(case), "model": bool(os.environ.get("LLM_GATEWAY_URL"))}}


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/start")
def start(s: Start, request: Request) -> dict:
    return answer(engine.act(engine.new(s.id, s.docs or DOCS), "read", {} if s.docs else {"by": "rules"}, visitor(request)))


@app.post("/api/do")
def do(d: Do, request: Request) -> dict:
    try:
        return answer(engine.act(d.case, d.action, d.args, visitor(request)))
    except (KeyError, TypeError, AttributeError, IndexError, ValidationError):
        raise engine.Refused(DAMAGED.rstrip(".")) from None


@app.post("/api/view")
def look(case: Case) -> dict:
    try:
        return answer(case)
    except (KeyError, TypeError, AttributeError, IndexError):
        raise engine.Refused(DAMAGED.rstrip(".")) from None


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
