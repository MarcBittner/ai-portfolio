from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .pipeline import ROLES, run, trace
from .sample import files

app = FastAPI(title="Portfolio load gate", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Decision(BaseModel):
    action: str = Field(max_length=20)
    reason: str = Field(min_length=3, max_length=200)
    by: str = Field(min_length=2, max_length=60)


class Request(BaseModel):
    decisions: dict[str, Decision] = Field(default_factory=dict, max_length=60)
    mapping: bool = False
    role: str = "asset"


def _decisions(body: Request) -> dict:
    return {k: {"action": v.action, "reason": v.reason.strip(), "by": v.by.strip()} for k, v in body.decisions.items()}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/files")
def handover():
    return files()


@app.post("/api/run")
def api_run(body: Request):
    if body.role not in ROLES:
        raise HTTPException(422, "role must be finance, operations or asset")
    try:
        return run(_decisions(body), body.mapping, body.role)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/trace/{site_id}/{month}")
def api_trace(site_id: str, month: str, body: Request):
    try:
        return trace(site_id, month, _decisions(body), body.mapping)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
