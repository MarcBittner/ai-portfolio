import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import runner
from .builds import BUILDS, CHUNK, CHUNKS
from .data import Test, read
from .jobs import Desk, Full, Job

DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
SAMPLE = Path(__file__).with_name("sample.csv")
MAX_BODY = 1_300_000
PRODUCTION = BUILDS["production"]

app = FastAPI(title="Message test engine gate", docs_url=None, redoc_url=None, openapi_url=None)
desk = Desk()


class Order(BaseModel):
    action: Literal["open", "run", "check"]
    build: str = "production"
    workers: int = Field(1, ge=1, le=runner.MAX_WORKERS)
    kill: bool = False
    csv: str | None = Field(None, max_length=1_000_000)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Send the size of the request."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "The file is over 1 MB."}, 413)
    response = await call_next(request)
    hashed = request.url.path.startswith("/assets/") and response.status_code == 200
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@lru_cache(1)
def sample() -> tuple[Test, runner.Run]:
    test = read(SAMPLE.read_text())
    return test, runner.run_here(test, PRODUCTION)


def opened(csv: str | None) -> tuple[Test, runner.Run]:
    if csv is None:
        return sample()
    test = read(csv)
    return test, runner.run_here(test, PRODUCTION)


def describe(test: Test, result: runner.Run) -> dict:
    return {"people": len(test.video), "videos": test.videos, "groups": test.groups, "notes": test.notes,
            "cells": runner.cells(test, result), "uncorrected": runner.uncorrected(test), "digest": result.digest}


@lru_cache(1)
def sample_view() -> dict:
    return describe(*sample())


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/setup")
def setup():
    return {
        "builds": [{"id": b.id, "name": b.name, "change": b.change} for b in BUILDS.values()],
        "draws": CHUNK * CHUNKS, "chunks": CHUNKS, "draws_per_chunk": CHUNK, "max_workers": runner.MAX_WORKERS,
        "test": sample_view(), "csv": SAMPLE.read_text(),
    }


@app.post("/api/jobs", status_code=202)
def order(o: Order):
    build = BUILDS.get(o.build)
    if build is None:
        raise HTTPException(422, "There is no such build.")

    def work(job: Job) -> dict:
        test, usual = opened(o.csv)
        if o.action == "open":
            return describe(test, usual)
        if o.action == "run":
            done = runner.run(test, build, o.workers, o.kill, job.watch)
            return {"build": build.id, "workers": o.workers, "kill": o.kill, "draws": done.draws, "digest": done.digest,
                    "different": done.different, "seconds": done.seconds, "cells": runner.cells(test, done)}
        found = runner.check(test, build, usual, job.tell, job.watch)
        return {"build": build.id, "ok": all(found["passed"].values()), "speed": found["speed"],
                "flips": found["flips"], "shift": found["shift"], "moved": found["moved"],
                "cells": runner.cells(test, found["run"])}

    try:
        return {"id": desk.add(work).id}
    except Full:
        raise HTTPException(429, "Six jobs are waiting already. Try again in a minute.") from None


@app.get("/api/jobs/{job_id}")
def view(job_id: str):
    found = desk.view(job_id)
    if found is None:
        raise HTTPException(404, "This job is gone, the server may have restarted. Run it again.")
    return found


if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
