"""Stateless: the browser holds the workspace and sends it with each request, so visitors do not meet and a restart loses nothing."""

import os
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from . import release, sample
from .artefacts import read

app = FastAPI(title="CRM release collision desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY, MAX_FILES, MAX_RECORDS = 1_500_000, 150, 300
_slots = BoundedSemaphore(2)

Files = dict[str, str]


class Replace(BaseModel):
    field: str = Field(max_length=80)
    from_: str = Field(alias="from", max_length=200)
    to: str = Field(max_length=200)


class Change(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    title: str = Field(max_length=200)
    owner: str = Field(max_length=60)
    asked_by: str = Field(default="", max_length=60)
    hours: float = Field(ge=0, le=200)
    saves: float = Field(ge=0, le=1000)
    deletes: list[str] = Field(default_factory=list, max_length=50)
    replaces: list[Replace] = Field(default_factory=list, max_length=20)
    files: Files = Field(default_factory=dict)


class Workspace(BaseModel):
    org: Files
    changes: list[Change] = Field(max_length=8)
    records: str = Field(max_length=300_000)
    events: str = Field(max_length=100_000)
    admins: dict[str, float] = Field(max_length=10)

    @model_validator(mode="after")
    def within_limits(self):
        if len(self.org) + sum(len(c.files) for c in self.changes) > MAX_FILES:
            raise ValueError(f"more than {MAX_FILES} files")
        if len({c.id for c in self.changes}) != len(self.changes):
            raise ValueError("two changes have the same number")
        if any(not 0 <= h <= 200 for h in self.admins.values()):
            raise ValueError("hours must be between 0 and 200")
        if len([x for x in self.records.splitlines() if x.strip()]) > MAX_RECORDS + 1:
            raise ValueError(f"more than {MAX_RECORDS} records")
        return self


class Check(BaseModel):
    workspace: Workspace
    included: list[str] = Field(max_length=8)
    fixes: list[str] = Field(default_factory=list, max_length=200)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST" and int(request.headers.get("content-length") or MAX_BODY + 1) > MAX_BODY:
        return JSONResponse({"detail": "That is more than this demo takes. Send fewer files."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(p) for p in first["loc"][2:])
    return JSONResponse({"detail": f"Cannot use this input: {where} {first['msg'].removeprefix('Value error, ')}"}, 422)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return sample.workspace()


def run(work, *args):
    if not _slots.acquire(timeout=12):
        raise HTTPException(429, "Other visitors are running checks. Try again in a few seconds.")
    try:
        return work(*args)
    finally:
        read.cache_clear()  # the files of a visitor do not outlive the request
        _slots.release()


@app.post("/api/check")
def check(c: Check) -> dict:
    return run(release.analyse, c.workspace.model_dump(by_alias=True), c.included, set(c.fixes))


@app.post("/api/best")
def best(c: Check) -> dict:
    return run(release.best, c.workspace.model_dump(by_alias=True))


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
