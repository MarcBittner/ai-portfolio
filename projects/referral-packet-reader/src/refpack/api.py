from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from refpack import __version__, data, draft, gateway, graph

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="referral-packet-reader", version=__version__)


class Config(BaseModel):
    mode: str = Field(default="hybrid", pattern="^(words|trigram|hybrid)$")
    k: int = Field(default=4, ge=1, le=8)
    ocr: bool = True
    dated: bool = True


class Ask(Config):
    packet: str = Field(max_length=1)
    field: str = Field(max_length=20)
    extra: str = Field(default="", max_length=3000)


def _checked(a: Ask) -> Ask:
    if a.packet not in data.PACKETS:
        raise HTTPException(404, "packet: unknown")
    if a.field not in graph.FIELDS:
        raise HTTPException(404, "field: unknown")
    return a


def _run(a: Ask) -> dict:
    return graph.run(a.packet, a.field, a.mode, a.k, a.ocr, a.dated, a.extra)


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html", headers={"cache-control": "no-store"})


@app.get("/api/packets")
def packets():
    return {"questions": data.QUESTIONS,
            "packets": {k: {"name": v["name"], "lines": graph.lines_of(k)} for k, v in data.PACKETS.items()}}


@app.post("/api/ask")
def ask(a: Ask):
    return _run(_checked(a))


@app.post("/api/eval")
def run_eval(c: Config):
    return graph.evaluate(c.mode, c.k, c.ocr, c.dated)


@app.post("/api/draft")
def model_draft(a: Ask, request: Request):
    result = _run(_checked(a))
    fwd = request.headers.get("x-forwarded-for", "")
    visitor = (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]
    return draft.draft(a.packet, a.field, result, a.extra, visitor, gateway.chat)
