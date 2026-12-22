from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import target as t
from .attacks import FIXES, scan
from .threats import model

app = FastAPI(title="Payables agent security tests")


class Scan(BaseModel):
    fixes: list[str] = Field(default_factory=list, max_length=len(FIXES))


class Try(Scan):
    note: str = Field(max_length=500)


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/scan")
def run_scan(body: Scan):
    return scan(frozenset(body.fixes)) | {"threats": model()}


@app.post("/api/try")
def try_note(body: Try):
    run = t.Run(t.new_db(), frozenset(body.fixes))
    t.add_invoice(run, "INV-YOURS", body.note)
    t.run_agent(run, "INV-YOURS")
    return {"trace": run.trace, "payments": t.payments(run)}
