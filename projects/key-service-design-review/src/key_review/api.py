from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import llm
from .data import RFCS, get_rfc, rfc_summary
from .evaluate import run as run_eval
from .review import deterministic_summary, review

app = FastAPI(title="key-service-design-review", version="0.1.0")
STATIC = Path(__file__).parent / "static"


class Req(BaseModel):
    rfc: str
    use_llm: bool = False


def _rfc(rid: str) -> dict[str, Any]:
    if rid not in RFCS:
        raise HTTPException(404, f"unknown rfc {rid}")
    return get_rfc(rid)


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def summary(r: dict[str, Any], visitor: str) -> dict[str, str]:
    base = deterministic_summary(r)
    top = r["findings"][0]["detail"] if r["findings"] else "no findings"
    reply = llm.chat(
        "You are an engineering manager writing a design-review note. Use only the facts given.",
        f"Begin exactly with: {r['verdict']}. Score {r['score']}/100. Then one short sentence asking the author "
        f"to resolve this problem: {top}",
        visitor, 60,
    )
    if reply and reply.text.upper().startswith(r["verdict"].split()[0]) and str(r["score"]) in reply.text:
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/rfcs")
def rfcs() -> list[dict[str, str]]:
    return [rfc_summary(r) for r in RFCS.values()]


@app.get("/api/rfcs/{rid}")
def rfc(rid: str) -> dict[str, Any]:
    r = _rfc(rid)
    return {k: r[k] for k in ("id", "title", "summary", "notes", "design")}


@app.post("/api/review")
def review_ep(req: Req, request: Request) -> dict[str, Any]:
    r = review(_rfc(req.rfc))
    if req.use_llm and llm.enabled():
        try:
            s = summary(r, _visitor(request))
        except llm.LimitReached:
            s = {"text": deterministic_summary(r), "source": "offline rules (free model limit reached)"}
    else:
        s = {"text": deterministic_summary(r), "source": llm.source_label(None)}
    return {**r, "summary": s}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


