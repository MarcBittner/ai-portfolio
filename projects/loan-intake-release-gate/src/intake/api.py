"""FastAPI service and one-page UI."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from intake import __version__, delivery, extract, gate, llm
from intake.documents import BY_ID, DOCUMENTS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="loan-intake-release-gate", version=__version__)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "documents": len(DOCUMENTS), "gateway": llm.configured()}


@app.get("/api/documents")
def documents() -> list[dict]:
    return [{k: d[k] for k in ("id", "kind", "title", "text")} for d in DOCUMENTS]


class ReadReq(BaseModel):
    document: str
    use_model: bool = False


@app.post("/api/read")
def read(req: ReadReq, request: Request) -> dict:
    doc = BY_ID.get(req.document)
    if not doc:
        raise HTTPException(404, "unknown document")
    source, proposal = "rules (no model call)", None
    if req.use_model:
        try:
            reply = llm.chat(*extract.prompt_for(doc), visitor=_visitor(request), max_tokens=120)
            proposal = extract.parse_reply(reply["text"], doc)
            if proposal is None:
                source = f"rules (the model reply from tier '{reply['tier']}' was not usable)"
            else:
                source = f"model, tier '{reply['tier']}' {reply['model']}".strip()
        except llm.GatewayUnavailable:
            source = "rules (model unavailable)"
    if proposal is None:
        proposal = extract.current(doc)
    return {"document": doc["id"], "source": source, "fields": extract.verify(doc, proposal)}


@app.get("/api/versions")
def versions() -> list[dict]:
    return [{"id": k, "title": v["title"], "pitch": v["pitch"]} for k, v in extract.VERSIONS.items()]


class GateReq(BaseModel):
    version: str


@app.post("/api/gate")
def run_gate(req: GateReq) -> dict:
    if req.version not in extract.VERSIONS:
        raise HTTPException(404, "unknown version")
    return gate.judge(req.version)


@app.get("/api/scorecard")
def scorecard() -> list[dict]:
    return delivery.scorecard()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
