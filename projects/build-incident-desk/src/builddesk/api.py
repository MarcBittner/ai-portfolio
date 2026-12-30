"""HTTP API and static page. Stateless: the browser keeps the visitor's incidents."""

from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import desk, triage

STATIC = Path(__file__).parent / "static"

SAMPLES = {
    "A cached file is gone": """INFO: Invocation ID: 7c1f9a2e-4b1d-4c8a-9a51-2f6d0e3b8c44
INFO: Analyzed 214 targets (0 packages loaded, 0 targets configured).
ERROR: /src/perception/BUILD:41:11: Linking perception/fusion_test failed: Exec failed due to IOException: //perception:fusion_test
com.google.devtools.build.lib.remote.common.CacheNotFoundException: Missing digest: 9f2c4e1ab7d3458cb1a6e0d9c5f4a8b2e7c1d6f30a9b8c7d6e5f4a3b2c1d0e9f/48213
INFO: Elapsed time: 512.4s, Critical Path: 201.7s
FAILED: Build did NOT complete successfully""",
    "Cluster full": """INFO: Invocation ID: 1b0d7c55-9e3a-4f21-8c6b-5a4d2e9f7b13
ERROR: /src/soc/BUILD:12:8: Compiling soc/dma.cc failed: (Exit 34): RESOURCE_EXHAUSTED: executor queue is full //soc:dma
FAILED: Build did NOT complete successfully""",
    "Certificate": """WARNING: Remote Cache: UNAVAILABLE: io exception
javax.net.ssl.SSLHandshakeException: CERTIFICATE_VERIFY_FAILED: certificate has expired
ERROR: Failed to query remote execution capabilities""",
    "Not in the rules": """ERROR: An error occurred during the fetch of repository 'toolchain_llvm':
   java.io.IOException: checksum was 0f3a but wanted 9bc1
ERROR: no such package '@toolchain_llvm//'""",
}


class Log(BaseModel):
    log: str = Field(min_length=1, max_length=200_000)


class Incident(BaseModel):
    id: str = Field(max_length=20)
    title: str = Field(max_length=300)
    customer: str = Field(max_length=80)
    severity: Literal["high", "normal"]
    status: Literal["open", "mitigated", "resolved"]
    known: str = Field(default="", max_length=1000)
    unknown: str = Field(default="", max_length=1000)
    next_step: str = Field(default="", max_length=1000)
    owner: str = Field(default="", max_length=10)
    update_by: str = Field(default="", max_length=20)


class Shift(BaseModel):
    day: date = date(2026, 3, 10)
    incidents: list[Incident] = Field(max_length=30)


app = FastAPI(title="Build incident desk")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/start")
def start() -> dict:
    return {"samples": SAMPLES, "incidents": desk.INCIDENTS, "tickets": desk.TICKETS, "patterns": desk.patterns()}


@app.post("/api/diagnose")
def diagnose(body: Log) -> dict:
    return triage.diagnose(body.log)


@app.post("/api/handover")
def handover(body: Shift) -> dict:
    return desk.handover([i.model_dump() for i in body.incidents], body.day)


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
