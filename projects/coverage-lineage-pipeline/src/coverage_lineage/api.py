from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import contract, pipeline

app = FastAPI(title="Coverage lineage pipeline")
STATIC = Path(__file__).parent / "static"


class Proposal(BaseModel):
    fields: dict[str, dict]


def _db(as_of: str | None):
    return pipeline.run(as_of)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/coverage")
def coverage(as_of: str | None = None, status: str = "published"):
    db = _db(as_of)
    rows = pipeline.coverage_rows(db, status)
    if status == "published":
        return {"contract_version": contract.CONTRACT_VERSION, "as_of": as_of,
                "items": [contract.to_contract(r).model_dump() for r in rows]}
    return {"as_of": as_of, "items": rows}


@app.get("/api/trace/{coverage_id}")
def trace(coverage_id: int, as_of: str | None = None):
    t = pipeline.trace(_db(as_of), coverage_id)
    if t is None:
        raise HTTPException(404, "unknown coverage id")
    return t


@app.get("/api/quality")
def quality(as_of: str | None = None):
    return pipeline.quality_summary(_db(as_of))


@app.get("/api/contract")
def get_contract():
    return contract.schema()


@app.post("/api/contract/check")
def check(p: Proposal):
    return contract.diff(p.fields)


@app.get("/api/reference")
def reference():
    db = _db(None)
    cur = db.execute("SELECT code, canonical, valid_from, valid_to, version FROM ref ORDER BY code, valid_from")
    return [dict(zip(("code", "canonical", "valid_from", "valid_to", "version"), r, strict=True)) for r in cur]
