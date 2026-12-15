from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import __version__, llm, seed
from .desk import KINDS, STANCES, Forbidden, NotFound, Refused, desk
from .evaluate import evaluate
from .rules import RULES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="luthor-demo", version=__version__)

Role = Literal["marketing", "compliance", "legal"]


class SubmitIn(BaseModel):
    kind: str
    title: str = Field(default="", max_length=120)
    fund: str = Field(default="", max_length=80)
    text: str = Field(default="", max_length=3000)
    reviewer: str = Field(min_length=2, max_length=60)
    role: Role


class ActorIn(BaseModel):
    reviewer: str = Field(min_length=2, max_length=60)
    role: Role


class DecisionIn(ActorIn):
    action: str
    text: str = Field(default="", max_length=600)
    reason: str = Field(default="", max_length=600)


class ApplyIn(ActorIn):
    source: str = Field(max_length=10)


class EscalateIn(ActorIn):
    reason: str = Field(default="", max_length=600)


class LegalIn(ActorIn):
    stance: str
    interpretation: str = Field(default="", max_length=600)
    wording: str = Field(default="", max_length=600)
    keywords: str = Field(default="", max_length=200)


class CitationIn(BaseModel):
    citation: str = Field(max_length=80)
    role: Role


class VerifyIn(BaseModel):
    csv: str = Field(max_length=400_000)


@app.exception_handler(Refused)
def refused(_: Request, exc: Refused) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(Forbidden)
def forbidden(_: Request, exc: Forbidden) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=403)


@app.exception_handler(NotFound)
def not_found(_: Request, exc: NotFound) -> JSONResponse:
    return JSONResponse({"detail": exc.args[0] if exc.args else "Not found."}, status_code=404)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "assets": len(desk.queue())}


@app.get("/api/meta")
def meta() -> dict:
    return {"rules": {k: {**v, "citation": desk.citations[k]} for k, v in RULES.items()}, "kinds": KINDS,
            "people": seed.PEOPLE, "stances": list(STANCES), "funds": [seed.NORTHFIELD, seed.CEDAR, seed.HARBOR],
            "sample": seed.SAMPLE_SUBMISSION}


@app.post("/api/reset")
def reset() -> dict:
    desk.reset()
    return {"assets": len(desk.queue())}


@app.get("/api/assets")
def assets() -> list[dict]:
    return desk.queue()


@app.post("/api/assets")
def submit(body: SubmitIn) -> dict:
    asset = desk.create_asset(body.kind, body.title, body.fund or seed.CEDAR, body.reviewer, body.text, body.role)
    return desk.get(asset["id"])


@app.get("/api/assets/{asset_id}")
def read(asset_id: str) -> dict:
    return desk.get(asset_id)


@app.post("/api/assets/{asset_id}/claims/{n}/decision")
def decide(asset_id: str, n: int, body: DecisionIn) -> dict:
    return desk.decide(asset_id, n, body.action, body.reviewer, body.role, body.text, body.reason)


@app.post("/api/assets/{asset_id}/claims/{n}/apply")
def apply(asset_id: str, n: int, body: ApplyIn) -> dict:
    return desk.apply_source(asset_id, n, body.source, body.reviewer, body.role)


@app.post("/api/assets/{asset_id}/claims/{n}/escalate")
def escalate(asset_id: str, n: int, body: EscalateIn) -> dict:
    desk.escalate(asset_id, n, body.reviewer, body.role, body.reason)
    return desk.get(asset_id)


@app.post("/api/assets/{asset_id}/claims/{n}/propose")
def propose(asset_id: str, n: int, request: Request) -> dict:
    with desk.lock:
        asset = desk._find(asset_id)
        if not 0 <= n < len(asset["claims"]) or not asset["claims"][n]["findings"]:
            raise HTTPException(404, "not a flagged claim")
        forwarded = request.headers.get("x-forwarded-for", "")
        visitor = forwarded.split(",")[0].strip() or (request.client.host if request.client else "")
        return llm.propose(asset, n, visitor)


@app.post("/api/assets/{asset_id}/approve", response_model=None)
def approve(asset_id: str, body: ActorIn) -> JSONResponse | dict:
    try:
        return desk.approve(asset_id, body.reviewer, body.role)
    except Refused as e:
        return JSONResponse({"detail": str(e), "asset": desk.get(asset_id)}, status_code=409)


@app.get("/api/legal")
def legal() -> dict:
    return desk.legal_queue()


@app.post("/api/escalations/{esc_id}/decision")
def legal_decision(esc_id: str, body: LegalIn) -> dict:
    return desk.legal_decide(esc_id, body.stance, body.interpretation, body.wording, body.keywords,
                             body.reviewer, body.role)


@app.get("/api/precedents")
def precedents() -> list[dict]:
    return desk.precedent_list()


@app.put("/api/policy/{rule}/citation")
def citation(rule: str, body: CitationIn) -> dict:
    return desk.set_citation(rule, body.citation, body.role)


@app.get("/api/assets/{asset_id}/verify")
def verify(asset_id: str) -> dict:
    return desk.verify_asset(asset_id)


@app.post("/api/assets/{asset_id}/tamper")
def tamper(asset_id: str) -> dict:
    return desk.tamper(asset_id)


@app.get("/api/assets/{asset_id}/export.csv")
def export_csv(asset_id: str) -> Response:
    return Response(desk.export_csv(asset_id), media_type="text/csv",
                    headers={"content-disposition": f'attachment; filename="{asset_id}-audit.csv"'})


@app.get("/api/assets/{asset_id}/export.pdf")
def export_pdf(asset_id: str) -> Response:
    return Response(desk.export_pdf(asset_id), media_type="application/pdf",
                    headers={"content-disposition": f'attachment; filename="{asset_id}-audit.pdf"'})


@app.post("/api/verify")
def verify_export(body: VerifyIn) -> dict:
    return desk.verify_csv(body.csv)


@app.get("/api/eval")
def run_eval() -> dict:
    return evaluate()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
