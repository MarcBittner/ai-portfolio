import json
import threading
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from . import memo
from .data_io import MAX_ROWS, MAX_TEXT, DataError, parse
from .engine import Settings, evaluate
from .similarity import near_copies

HERE = Path(__file__).parent
MAX_BODY = 6_000_000
# One upload at a time keeps memory flat on a small machine. The sample has its own lock, so nobody
# opening the page waits for another visitor's file.
BUSY = threading.Lock()
SAMPLE = threading.Lock()
# Waiting uploads are held in memory, so only a few may wait.
UPLOADS = threading.BoundedSemaphore(3)

app = FastAPI(title="injection detector ship gate")


class Body(BaseModel):
    source: Literal["sample", "upload"] = "sample"
    data: str | None = None
    training: str | None = None
    settings: Settings = Field(default_factory=Settings)
    relabel: dict[str, dict[str, str]] = Field(default_factory=dict, max_length=200)


@lru_cache(maxsize=1)
def sample():
    rows = parse((HERE / "data" / "eval.csv").read_text(encoding="utf-8"))
    training = (HERE / "data" / "candidate_training.txt").read_text(encoding="utf-8").splitlines()
    return rows, training, near_copies([r.text for r in rows], training)


def judge(body: Body) -> dict:
    with SAMPLE if body.source == "sample" else BUSY:
        if body.source == "sample":
            rows, training, similarity = sample()
        else:
            if body.data is None:
                raise DataError("choose a results file first")
            rows = parse(body.data)
            safe = (body.training or "").encode("utf-8", "replace").decode()
            training = [line[:MAX_TEXT] for line in safe.splitlines() if line.strip()]
            if len(training) > MAX_ROWS:
                raise DataError(f"more than {MAX_ROWS} training prompts; send a sample of them")
            similarity = None
        result = evaluate(rows, training, body.settings, body.relabel, similarity)
    result["headline"] = memo.headline(result)
    return result


async def read_body(request: Request) -> Body:
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY:
            raise HTTPException(413, "the request is over 6 MB; send a sample of the prompts")
    try:
        return Body.model_validate(json.loads(raw) if raw else {})
    except ValidationError as error:
        first = error.errors()[0]
        where = ".".join(str(p) for p in first["loc"]) or "request"
        raise HTTPException(422, f"{where}: {first['msg']}") from None
    except (ValueError, RecursionError):
        raise HTTPException(422, "the request body is not valid JSON") from None


async def judged(request: Request) -> dict:
    body = await read_body(request)
    slot = UPLOADS if body.source == "upload" else None
    if slot and not slot.acquire(blocking=False):
        raise HTTPException(409, "other uploads are being judged; try again in a moment")
    try:
        return await run_in_threadpool(judge, body)
    except DataError as error:
        raise HTTPException(422, str(error)) from None
    finally:
        if slot:
            slot.release()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/evaluate")
async def api_evaluate(request: Request):
    return await judged(request)


@app.post("/api/memo")
async def api_memo(request: Request):
    result = await judged(request)
    return await run_in_threadpool(memo.write, result)


@app.get("/api/defaults")
def defaults():
    return Settings().model_dump()


@app.get("/sample/eval.csv")
def sample_file():
    return PlainTextResponse((HERE / "data" / "eval.csv").read_text(encoding="utf-8"),
                             headers={"Content-Disposition": 'attachment; filename="eval.csv"'})


@app.get("/sample/candidate_training.txt")
def sample_training():
    return PlainTextResponse((HERE / "data" / "candidate_training.txt").read_text(encoding="utf-8"),
                             headers={"Content-Disposition": 'attachment; filename="candidate_training.txt"'})


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
