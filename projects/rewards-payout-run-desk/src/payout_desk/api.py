"""FastAPI service: run a payout batch, then reconcile it against a provider settlement file."""

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from payout_desk import __version__, engine, llm

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="rewards-payout-run-desk", version=__version__)
STATE: dict = {}


class RunReq(BaseModel):
    double_submit: bool = False
    flaky: bool = True
    idempotent: bool = True


class ReconReq(BaseModel):
    file: str = "messy"
    model: bool = False


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/recipients")
def recipients():
    r = engine.recipients()
    return {"recipients": [{k: x[k] for k in ("id", "cents", "rail", "country", "kyc_ok")} for x in r],
            "total_cents": sum(x["cents"] for x in r)}


@app.post("/api/run")
def run(req: RunReq):
    r, summary = engine.execute(req.double_submit, req.flaky, req.idempotent)
    STATE["run"] = r
    return {"summary": summary, "payments": list(r.payments.values()), "ledger": r.ledger[:60]}


@app.post("/api/reconcile")
def reconcile(req: ReconReq, x_visitor_id: str = Header(default="")):
    if req.file not in ("clean", "messy"):
        raise HTTPException(422, "unknown settlement file")
    if "run" not in STATE:
        raise HTTPException(409, "run the batch first")
    r = STATE["run"]
    rows = engine.bank_file(r, req.file)
    breaks = engine.reconcile(r, rows)
    matched = sum(p["status"] == "settled" for p in r.payments.values())
    note = engine.facts(breaks, matched)
    out = {"bank_rows": len(rows), "breaks": breaks, "note": note, "source": "rules",
           "status": "written by code"}
    if req.model:
        try:
            m = llm.note(note, x_visitor_id)
        except llm.GatewayUnavailable as e:
            out["status"] = f"model unavailable ({e}); showing the code-written note"
        else:
            out.update(tier=m["tier"], label=m["label"])
            if m["problems"]:
                out.update(status="model wording rejected by the checks", rejected=m["problems"],
                           rejected_text=m["text"])
            else:
                out.update(note=m["text"], source="model",
                           status="model wording, numbers and payment ids checked against the reconciliation")
    return out


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
