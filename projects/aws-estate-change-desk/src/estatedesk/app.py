from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import accounts, certs, edge

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="AWS estate change desk")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class CertRequest(BaseModel):
    window: int = Field(default=30, ge=1, le=365)
    added: list[certs.Cert] = Field(default_factory=list, max_length=50)


class FixRequest(CertRequest):
    host: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/certificates")
def certificates(req: CertRequest):
    return certs.review(certs.INVENTORY + req.added, req.window, date.today())


@app.post("/api/certificates/fix")
def certificate_fix(req: FixRequest):
    for c in certs.INVENTORY + req.added:
        if c.host == req.host:
            return certs.fix(c, req.window)
    raise HTTPException(404, "No certificate for that host")


@app.post("/api/edge/replay")
def edge_replay(rules: edge.Rules):
    return edge.plan(rules)


@app.get("/api/accounts")
def account_list():
    return {"accounts": accounts.ACCOUNTS, "main": accounts.MAIN_CIDR,
            "workloads": list(accounts.WORKLOADS.values())}


@app.post("/api/accounts/assess")
def account_assess(move: accounts.Move):
    if move.workload not in accounts.WORKLOADS:
        raise HTTPException(404, "No such workload")
    try:
        return accounts.assess(move)
    except ValueError as e:
        raise HTTPException(422, f"Address range: {e}") from e
