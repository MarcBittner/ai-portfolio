import os
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import service
from .model import ConfigError
from .network import PackageError
from .sample import sample_package

MAX_BODY = 2_000_000
# Two searches at a time keep the box responsive for everyone else.
_slots = threading.Semaphore(2)


class Device(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    site: str = Field(min_length=1, max_length=40)
    layer: Literal["outer", "inner"]
    hub: bool = False
    config: str = Field(max_length=300_000)


class Change(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    device: str = Field(max_length=60)
    title: str = Field("", max_length=120)
    part: Literal["add", "retire"] | None = None
    text: str = Field(max_length=50_000)


class SiteOptions(BaseModel):
    may_go_dark: bool = False
    console: bool = False
    nat: bool = False


class Settings(BaseModel):
    min_paths: int = Field(1, ge=1, le=4)
    window_start: str = Field("22:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    window_hours: float = Field(4, gt=0, le=24)
    step_minutes: int = Field(15, ge=1, le=240)
    sites: dict[str, SiteOptions] = {}


class Run(BaseModel):
    done: list[str] = []
    failed: list[str] = []


class Package(BaseModel):
    devices: list[Device] = Field(min_length=1, max_length=40)
    changes: list[Change] = Field(min_length=1, max_length=60)
    settings: Settings = Settings()
    run: Run | None = None


class FixRequest(BaseModel):
    package: Package
    ids: list[str] = Field(min_length=1, max_length=40)


app = FastAPI(title="Dual-tunnel cutover planner")


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length")
        if size is None or not size.isdigit():
            return JSONResponse({"detail": "a content length is required"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "the package is larger than 2 MB"}, 413)
    return await call_next(request)


@app.exception_handler(PackageError)
@app.exception_handler(ConfigError)
async def unreadable(_, exc):
    return JSONResponse({"detail": str(exc)}, 422)


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return Package(**sample_package())


@app.post("/api/analyze")
def analyze(package: Package):
    with _slots:
        return service.analyze(package.model_dump())


@app.post("/api/fix")
def fix(request: FixRequest):
    with _slots:
        return Package(**service.fix(request.package.model_dump(), request.ids))


@app.post("/api/bridge")
def bridge(package: Package):
    with _slots:
        return Package(**service.bridge(package.model_dump()))


_dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True))
