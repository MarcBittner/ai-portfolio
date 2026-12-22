import logging
import time
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import pipeline, sample

log = logging.getLogger("uvicorn.error")
app = FastAPI(title="Agency data load gate")
PAGE = Path(__file__).parent / "static" / "index.html"


class RunRequest(BaseModel):
    delivery: str
    apply_mapping: bool = False
    released_by: str = Field("", max_length=60)
    reason: str = Field("", max_length=200)


def checked(key: str) -> str:
    if key not in sample.DELIVERIES:
        raise HTTPException(404, "unknown delivery")
    return key


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/deliveries")
def deliveries() -> list[dict[str, str]]:
    return [{"key": k, "label": v} for k, v in sample.DELIVERIES.items()]


@app.post("/api/runs")
def runs(req: RunRequest) -> dict:
    started = time.perf_counter()
    result = pipeline.run(checked(req.delivery), req.apply_mapping, req.released_by, req.reason)
    result["elapsed_ms"] = round(1000 * (time.perf_counter() - started))
    log.info("run delivery=%s status=%s quarantined=%s ms=%s", req.delivery, result["status"], result.get("rows_quarantined", "-"), result["elapsed_ms"])
    return result


@app.get("/api/features.csv", response_class=PlainTextResponse)
def features_csv(delivery: str, apply_mapping: bool = False, released_by: str = "", reason: str = "") -> PlainTextResponse:
    result = pipeline.run(checked(delivery), apply_mapping, released_by, reason)
    if result["status"] != "published":
        raise HTTPException(409, "this delivery is held, nothing is published")
    return PlainTextResponse(pd.DataFrame(result["features"]).to_csv(index=False), media_type="text/csv")


@app.get("/api/lineage")
def lineage(delivery: str, facility_id: str, apply_mapping: bool = False) -> list[dict]:
    return pipeline.lineage(checked(delivery), facility_id, apply_mapping)
