from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import governance, pipeline

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
app = FastAPI(title="Warehouse morning run desk")

Fault = Literal["none", "short", "stale", "auth", "rename", "dupes", "blip"]
Fix = Literal["full_resync", "resume_sync", "rotate_secret", "map_column", "dedupe"]


class Night(BaseModel):
    fault: Fault = "none"


class Recovery(BaseModel):
    fault: Fault
    fix: Fix


class Note(BaseModel):
    fault: Fault
    fix: Fix | None = None


class Access(BaseModel):
    role: Literal["sales_west", "sales_east", "analyst", "svc_powerbi", "svc_ingest"]
    object: Literal["raw_orders", "stg_orders", "fct_margin"]
    privilege: Literal["select", "insert", "update"] = "select"


class Change(BaseModel):
    change: Literal["add_sku_band", "join_history", "rename_margin"]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def home():
    return FileResponse(WEB / "index.html")


@app.get("/api/start")
def start():
    return {"faults": {k: v["name"] for k, v in pipeline.FAULTS.items()}, "fixes": pipeline.FIXES,
            "roles": {k: v["name"] for k, v in governance.ROLES.items()}, "objects": governance.OBJECTS,
            "changes": {k: v["name"] for k, v in governance.CHANGES.items()}}


@app.post("/api/run")
def run(night: Night):
    return pipeline.run(night.fault)


@app.post("/api/recover")
def recover(r: Recovery):
    return pipeline.recover(r.fault, r.fix)


@app.post("/api/query")
def query(a: Access):
    return governance.query(a.role, a.object)


@app.post("/api/grant")
def grant(a: Access):
    return governance.review_grant(a.role, a.object, a.privilege)


@app.post("/api/release")
def release(c: Change):
    return governance.release(c.change)


@app.post("/api/runbook", response_class=PlainTextResponse)
def runbook(n: Note):
    return pipeline.runbook(n.fault, n.fix)
