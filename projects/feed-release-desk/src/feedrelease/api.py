import pathlib

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .contract import Contract
from .handoff import expectations, runbook
from .pipeline import FileRejected, run
from .samples import samples

app = FastAPI(title="Feed release desk")
STATIC = pathlib.Path(__file__).parent / "static"


class Load(BaseModel):
    csv: str = Field(max_length=200_000)
    contract: Contract = Contract()


class Publish(Load):
    approver: str = Field(max_length=80)
    reviewed_digest: str = Field(max_length=16)
    released: list[str] = Field(default_factory=list, max_length=100)
    asks: list[str] = Field(default_factory=list, max_length=20)


def _run(req: Load) -> dict:
    try:
        return run(req.csv, req.contract)
    except FileRejected as e:
        raise HTTPException(422, str(e)) from e


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/samples")
def get_samples():
    return samples()


@app.post("/api/run")
def post_run(req: Load):
    return {**_run(req), "databricks_sql": expectations(req.contract)}


@app.post("/api/publish")
def post_publish(req: Publish):
    result = _run(req)
    if result["digest"] != req.reviewed_digest:
        raise HTTPException(409, "The file or the rules changed after you reviewed them. Run it again first.")
    failed = [c["name"] for c in result["checks"] if not c["ok"]]
    if failed:
        raise HTTPException(409, "Release blocked. Failing: " + "; ".join(failed))
    if not req.approver.strip():
        raise HTTPException(409, "A named person has to approve the release.")
    release_id = "rel-" + result["digest"][:8]
    if release_id in req.released:
        raise HTTPException(409, f"This file was already released as {release_id}. Nothing is loaded twice.")
    return {"release_id": release_id, "runbook": runbook(result, req.contract, req.approver, req.asks, release_id)}
