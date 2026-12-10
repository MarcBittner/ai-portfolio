"""FastAPI service and the one-page UI. State is in memory."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from drill import __version__, engine, gateway, ledger, narrative

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="lab-pipeline-recovery-drill-tracker", version=__version__)
log = ledger.Ledger()


def _drill(did: str) -> dict:
    if did not in engine.DRILL:
        raise HTTPException(404, f"unknown drill {did!r}")
    return engine.DRILL[did]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": gateway.configured()}


@app.get("/api/board")
def board() -> dict:
    signed = {r["drill"] for r in log.records}
    return {"today": engine.TODAY.isoformat(), "cadence_days": engine.CADENCE_DAYS,
            "services": [{**row, "signed": row["drill"] in signed} for row in engine.board()]}


@app.get("/api/drill/{did}")
def drill(did: str) -> dict:
    d = _drill(did)
    return {"drill": d, "service": engine.SERVICE[d["service"]], "score": engine.score(d)}


class SummaryReq(BaseModel):
    use_model: bool = False


@app.post("/api/summary/{did}")
def summary(did: str, req: SummaryReq, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return narrative.write(_drill(did), req.use_model, visitor)


@app.get("/api/bad-drafts")
def bad_drafts() -> list[dict]:
    return [{**b, "problems": narrative.verify(engine.DRILL[b["drill"]], b["text"])} for b in narrative.BAD_DRAFTS]


class SignReq(BaseModel):
    reviewer: str = Field(max_length=60)
    summary: str = Field(max_length=600)
    owner: str = Field("", max_length=60)
    due: str = Field("", pattern=r"^(\d{4}-\d{2}-\d{2})?$")


@app.post("/api/sign/{did}")
def sign(did: str, req: SignReq) -> dict:
    try:
        return log.sign(_drill(did), req.reviewer, req.summary, req.owner, req.due)
    except ledger.Refused as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/api/evidence")
def evidence() -> dict:
    return {"records": log.records, "chain": ledger.verify_chain(log.records)}


@app.post("/api/tamper-test")
def tamper() -> dict:
    try:
        return ledger.tamper_test(log.records)
    except ledger.Refused as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/api/report.md", response_class=PlainTextResponse)
def report() -> str:
    return ledger.report(log.records)


@app.post("/api/reset")
def reset() -> dict:
    log.records.clear()
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
