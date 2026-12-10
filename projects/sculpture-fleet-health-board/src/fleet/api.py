from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import diagnose, domain, llm

app = FastAPI(title="Sculpture fleet health board")
STATIC = Path(__file__).parent / "static"


class DiagnoseIn(BaseModel):
    controller: str
    use_model: bool = True


class RolloutIn(BaseModel):
    release: str
    stage: Literal["canary", "wave", "all"] = "canary"


@app.get("/health")
def health():
    return {"ok": True, "gateway_configured": llm.available()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/board")
def board():
    return domain.board()


@app.get("/api/evidence/{cid}")
def evidence(cid: str):
    if cid not in domain.LOGS:
        raise HTTPException(404, "no open incident for that controller")
    return {"controller": cid, "lines": domain.evidence(cid)}


@app.post("/api/diagnose")
def run_diagnose(body: DiagnoseIn, request: Request):
    if body.controller not in domain.LOGS:
        raise HTTPException(404, "no open incident for that controller")
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    result = diagnose.diagnose(body.controller, body.use_model, forwarded)
    return {**result, "layers": domain.LAYERS, "playbook": domain.ADVICE[result["answer"]["layer"]]}


@app.post("/api/rollout")
def rollout(body: RolloutIn):
    if body.release not in domain.RELEASES:
        raise HTTPException(422, "unknown release")
    return domain.rollout(body.release, body.stage)
