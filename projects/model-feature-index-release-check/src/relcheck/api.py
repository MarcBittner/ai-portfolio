import threading
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from relcheck import __version__, release

PAGE = Path(__file__).parent / "static" / "index.html"
FIRST = {"version": 1, "lineage": "in-use", "join": "as_of", "refresh_days": 7}
_registries: OrderedDict[str, list] = OrderedDict()
_work = threading.Lock()  # one piece of model work at a time: the host is small

app = FastAPI(title="model-feature-index-release-check", version=__version__)


class Release(BaseModel):
    join: Literal["latest", "as_of"]
    refresh_days: Literal[1, 7, 30]
    rebuilt: bool
    probes: int = Field(ge=1, le=16)
    peak_rps: int = Field(ge=5, le=200)
    cache_hit: float = Field(ge=0, le=0.8)
    max_replicas: int = Field(ge=1, le=24)


class Month(BaseModel):
    market: Literal["usual", "shifted"]


def _registry(sid: str) -> list:
    sid = (sid or "anon")[:40]
    if sid not in _registries:
        _registries[sid] = [dict(FIRST)]
        while len(_registries) > 100:
            _registries.popitem(last=False)
    _registries.move_to_end(sid)
    return _registries[sid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/registry")
def registry(x_session: str = Header(default="")) -> list:
    with _work:
        return _registry(x_session)


@app.post("/api/check")
def check(body: Release) -> dict:
    with _work:
        return release.check(**body.model_dump())


@app.post("/api/promote")
def promote(body: Release, x_session: str = Header(default="")) -> list:
    with _work:
        report = release.check(**body.model_dump())
        if not report["promote"]:
            raise HTTPException(409, "A release with a failed check is not promoted.")
        reg = _registry(x_session)
        if len(reg) < 20 and reg[-1]["lineage"] != report["lineage"]:
            reg.append({"version": len(reg) + 1, "lineage": report["lineage"],
                        "join": body.join, "refresh_days": body.refresh_days})
        return reg


@app.post("/api/rollback")
def rollback(x_session: str = Header(default="")) -> list:
    with _work:
        reg = _registry(x_session)
        if len(reg) > 1:
            reg.pop()
        return reg


@app.post("/api/month")
def month(body: Month, x_session: str = Header(default="")) -> dict:
    with _work:
        live = _registry(x_session)[-1]
        return {"version": live["version"]} | release.monitor(live["join"], live["refresh_days"], body.market)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(PAGE)
