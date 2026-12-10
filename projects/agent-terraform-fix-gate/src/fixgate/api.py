from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import gate, llm, model, pr, scoreboard
from .findings import BY_ID, FINDINGS, GUIDANCE

app = FastAPI(title="Agent Terraform fix gate")
AUDIT: list[dict] = []


class DraftIn(BaseModel):
    finding: str
    draft: str = Field(max_length=8000)


class ApproveIn(DraftIn):
    approver: str = ""


class ModelIn(BaseModel):
    finding: str
    guided: bool = True


def _finding(fid: str) -> dict:
    if fid not in BY_ID:
        raise HTTPException(404, "no such finding")
    return BY_ID[fid]


def _reviewed(finding: dict, draft: str) -> dict:
    result = gate.review(draft, finding)
    if not result["findings"]:
        result["pr"] = pr.describe(finding, draft, result)
    return result


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "llm_gateway": llm.configured()}


@app.get("/api/findings")
def findings() -> dict:
    return {"findings": FINDINGS, "guidance": GUIDANCE}


@app.post("/api/review")
def review(body: DraftIn) -> dict:
    return _reviewed(_finding(body.finding), body.draft)


@app.post("/api/model-draft")
def model_draft(body: ModelIn, request: Request) -> dict:
    finding = _finding(body.finding)
    out = model.draft(finding, body.guided, request.client.host if request.client else "")
    out["result"] = _reviewed(finding, out["draft"])
    return out


@app.post("/api/approve")
def approve(body: ApproveIn) -> dict:
    finding = _finding(body.finding)
    ok, why = pr.approve(finding, gate.review(body.draft, finding), body.approver)
    AUDIT.append({"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "finding": finding["id"], "approver": body.approver[:40], "result": why})
    del AUDIT[:-20]
    return {"approved": ok, "message": why}


@app.get("/api/audit")
def audit() -> list:
    return AUDIT[::-1]


@app.get("/api/scoreboard")
def score() -> dict:
    return scoreboard.run()
