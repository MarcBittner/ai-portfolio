from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import ledger as lg
from . import nacha

app = FastAPI(title="Payroll batch ledger guard")
L = lg.Ledger()
STATIC = Path(__file__).parent / "static"


class Batch(BaseModel):
    file: str


class Return(BaseModel):
    code: str


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def sample(kind: str = "good") -> dict:
    text = nacha.build_file(lg.sample_entries())
    lines = text.split("\n")
    if kind == "bad_routing":
        lines[2] = lines[2][:3] + "091000010" + lines[2][12:]
    elif kind == "tampered_total":
        lines[2] = lines[2][:29] + "0000184251" + lines[2][39:]
    elif kind != "good":
        raise HTTPException(404, "unknown sample")
    return {"file": "\n".join(lines)}


@app.post("/api/batches")
def submit(b: Batch, idempotency_key: str = Header(...)) -> JSONResponse:
    try:
        r = L.submit(b.file, idempotency_key)
    except lg.Rejected as e:
        return JSONResponse({"rejected": [i.__dict__ for i in e.issues]}, status_code=422)
    except lg.Conflict as e:
        raise HTTPException(409, str(e)) from e
    return JSONResponse(r.__dict__, status_code=200 if r.replayed else 201)


@app.get("/api/payments")
def payments() -> dict:
    return {"payments": L.payments(), "balances": L.balances()}


@app.get("/api/journal")
def journal() -> dict:
    return {"journal": L.journal()}


@app.post("/api/payments/{pid}/settle")
def settle(pid: int) -> dict:
    try:
        L.settle(pid)
    except KeyError as e:
        raise HTTPException(404, "no such payment") from e
    except lg.IllegalTransition as e:
        raise HTTPException(409, str(e)) from e
    return {"ok": True}


@app.post("/api/payments/{pid}/return")
def return_payment(pid: int, r: Return) -> dict:
    try:
        L.return_payment(pid, r.code)
    except KeyError as e:
        raise HTTPException(404, "no such payment") from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    except lg.IllegalTransition as e:
        raise HTTPException(409, str(e)) from e
    return {"ok": True}


@app.get("/api/invariants")
def invariants(corrupt: str | None = None) -> dict:
    if corrupt:
        try:
            return {"checks": lg.corrupted_copy(L, corrupt), "corrupted": corrupt}
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
    return {"checks": L.check_invariants(), "corrupted": None}


@app.post("/api/reset")
def reset() -> dict:
    global L
    L = lg.Ledger()
    return {"ok": True}
