import json
import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import abtest, board, review, upload

MOST_BYTES = 3_000_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
COVERAGE = json.loads((board.DATA / "coverage.json").read_text())
app = FastAPI(title="Retriever A/B test gate")

Run = Literal["a", "b", "c", "d"]
Depth = Literal[50, 100, 200]
Days = Annotated[int, Field(ge=1, le=board.INFO["log_days"])]
Share = Annotated[float, Field(ge=0, le=0.5)]
Smallest = Annotated[float, Field(ge=0.005, le=0.5)]
Cap = Annotated[float | None, Field(ge=1, le=1_000_000)]


class Settings(BaseModel):
    beside: bool = False
    depth: Depth = 100
    days: Days = board.INFO["log_days"]
    smallest: Smallest = 0.03
    harm: Share = 0.02
    cap: Cap = None


class Trial(BaseModel):
    run: Run
    beside: bool = False
    depth: Depth = 100
    smallest: Smallest = 0.03
    seed: int = Field(default=1, ge=1, le=1_000_000)


class OwnLog(BaseModel):
    text: str
    days: float = Field(gt=0, le=3650)
    smallest: Smallest = 0.03
    harm: Share = 0.02
    cap: Cap = None


@app.middleware("http")
async def limit_size(request: Request, go):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MOST_BYTES or
                                     "transfer-encoding" in request.headers):
        return JSONResponse({"detail": f"The log is larger than {MOST_BYTES // 1_000_000} MB."}, 413)
    response = await go(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def plain_errors(_: Request, error: RequestValidationError):
    first = error.errors()[0]
    return JSONResponse({"detail": f"{first['loc'][-1]}: {first['msg']}"}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/info")
def info() -> dict:
    return {**board.INFO, "coverage": COVERAGE}


@app.post("/api/review")
def sample_review(s: Settings) -> dict:
    return review.sample(s.beside, s.depth, s.days, s.smallest, s.harm, s.cap)


@app.post("/api/abtest")
def ab_test(t: Trial) -> dict:
    r = abtest.run_test(t.run, t.beside, t.depth, t.smallest, t.seed)
    return {**r, "lift": r["lift"].json()}


@app.post("/api/own-log")
def own_log(o: OwnLog) -> dict:
    try:
        return review.own(upload.parse(o.text), o.days, o.smallest, o.harm, o.cap)
    except upload.BadLog as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/example-log")
def example_log(run: Run = "d", beside: bool = False, depth: Depth = 100, few: bool = False) -> PlainTextResponse:
    text = upload.example(run, beside, depth, board.INFO["log_days"], 60 if few else None)
    return PlainTextResponse(text, headers={"content-disposition": f'attachment; filename="run-{run}-log.csv"'})


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
