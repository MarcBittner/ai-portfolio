from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .gate import LIMITS, judge, parse_csv
from .release import LIVE, ReleaseError, Store, evaluate
from .world import PROMPTS

STATIC = Path(__file__).parent / "static"
MAX_BODY = 200_000

app = FastAPI(title="recommender-release-gate", docs_url=None, redoc_url=None)
store = Store()


class Bundle(BaseModel):
    model: Literal["ranker-small", "ranker-large"]
    prompt: Literal["v3", "v4"]
    catalogue: Literal["2026-11", "2026-12"]
    top_k: Literal[3, 5]
    policy_filter: bool


class Limits(BaseModel):
    max_drop: float = Field(LIMITS["max_drop"], ge=0, le=1)
    max_slice_drop: float = Field(LIMITS["max_slice_drop"], ge=0, le=1)
    p95_ms: float = Field(LIMITS["p95_ms"], ge=1, le=60000)
    usd_per_1000: float = Field(LIMITS["usd_per_1000"], ge=0, le=1000)


class Who(BaseModel):
    session: str = Field(min_length=8, max_length=64)


class EvaluateIn(Who):
    bundle: Bundle
    limits: Limits = Limits()


class ReleaseIn(EvaluateIn):
    approver: str = Field("", max_length=60)
    reason: str = Field("", max_length=300)


class CsvIn(BaseModel):
    csv: str
    limits: Limits = Limits()


@app.exception_handler(ReleaseError)
async def _release_error(_: Request, exc: ReleaseError):
    return JSONResponse({"error": exc.message}, status_code=exc.status)


@app.exception_handler(RequestValidationError)
async def _invalid(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    return JSONResponse({"error": f"{first['loc'][-1]}: {first['msg']}"}, status_code=422)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length")
        if length is None or not length.isdigit() or int(length) > MAX_BODY:
            return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/setup")
def setup():
    return {"live": LIVE, "limits": LIMITS, "prompts": PROMPTS}


@app.post("/api/evaluate")
def do_evaluate(body: EvaluateIn):
    s = store.get(body.session)
    return {**evaluate(s.live, body.bundle.model_dump(), body.limits.model_dump()), "state": s.snapshot()}


@app.post("/api/release")
def release(body: ReleaseIn):
    s = store.get(body.session)
    s.start(body.bundle.model_dump(), body.approver, body.reason, body.limits.model_dump())
    return s.snapshot()


@app.post("/api/widen")
def widen(body: Who):
    s = store.get(body.session)
    s.widen()
    return s.snapshot()


@app.post("/api/rollback")
def rollback(body: Who):
    s = store.get(body.session)
    s.rollback()
    return s.snapshot()


@app.post("/api/results")
def results(body: CsvIn):
    try:
        live, new = parse_csv(body.csv)
        return judge(live, new, body.limits.model_dump())
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=422)
