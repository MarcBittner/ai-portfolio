from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .feed import make_hospitals
from .pipeline import run
from .store import Store

app = FastAPI(title="hospital-feed-etl-pipeline")
STATIC = Path(__file__).parent / "static"
STATE: dict[str, Store] = {"store": Store()}


class RunRequest(BaseModel):
    scenario: str = "flaky"
    crash: bool = False
    fresh: bool = True


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.post("/api/run")
async def api_run(req: RunRequest) -> dict[str, object]:
    if req.fresh:
        STATE["store"] = Store()
    store = STATE["store"]
    hospitals = make_hospitals(scenario="clean" if req.scenario == "clean" else "flaky")
    rep = await run(hospitals, store, crash_source="river-medical" if req.crash else None)
    return {"report": asdict(rep), "counts": store.counts(), "rows": store.rows(),
            "quarantine": store.quarantined()}
