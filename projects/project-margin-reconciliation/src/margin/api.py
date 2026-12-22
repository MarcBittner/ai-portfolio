import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from margin import db

WEB = Path(__file__).parent / "web"
MODEL_DIR = Path(os.environ.get("MODEL_DIR", Path(__file__).parents[2] / "model"))
Practice = Literal["All", "Architecture", "Geospatial", "Infrastructure"]


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not db.ready():
        db.reset()
    yield


app = FastAPI(title="Project margin reconciliation", lifespan=lifespan)


class Fix(BaseModel):
    kind: Literal["duplicate_batch", "unknown_code", "manual_accrual"]
    ref: str
    target: str | None = None


def measures() -> list[dict]:
    text = (MODEL_DIR / "tables" / "fact_project_finance.tmdl").read_text()
    found = re.findall(r"^\tmeasure '?(.+?)'? = (.+)$", text, re.MULTILINE)
    return [{"name": name, "dax": dax} for name, dax in found]


@app.get("/health")
def health() -> dict:
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok", "database": "postgresql"}


@app.get("/api/report")
def report(practice: Practice = "All") -> dict:
    # The ledger check covers every practice, so only the unrestricted view gets it.
    return {"projects": db.projects(practice), "close": db.close_status() if practice == "All" else None}


@app.get("/api/projects/{code}")
def project(code: str, practice: Practice = "All") -> list[dict]:
    rows = db.months(practice, code)
    if not rows:
        raise HTTPException(404, "No such project in this view")
    return rows


@app.get("/api/measures")
def model_measures() -> list[dict]:
    return measures()


@app.post("/api/fix")
def apply_fix(body: Fix) -> dict:
    if not db.fix(body.kind, body.ref, body.target):
        raise HTTPException(409, "That exception is not open, or the target project does not exist")
    return {"saved": True}


@app.post("/api/refresh")
def run_refresh() -> dict:
    db.refresh()
    return {"refreshed": True}


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"reset": True}


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
