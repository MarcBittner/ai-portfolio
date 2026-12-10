from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import llm
from .pipeline import VERSIONS, doc, question_by_id, run
from .scorecard import gate, prometheus

app = FastAPI(title="RAG step scorecard")
STATIC = Path(__file__).parent / "static"


def _version(name: str):
    if name not in VERSIONS:
        raise HTTPException(404, "unknown version")
    return VERSIONS[name]


def _question(qid: str):
    q = question_by_id(qid)
    if not q:
        raise HTTPException(404, "unknown question")
    return q


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "versions": list(VERSIONS)}


@app.get("/api/versions")
def versions() -> list[dict]:
    return [{"name": v.name, "note": v.note} for v in VERSIONS.values()]


@app.get("/api/gate/{candidate}")
def gate_(candidate: str) -> dict:
    _version(candidate)
    return gate(candidate)


@app.get("/api/runs/{version}/{qid}")
def trace(version: str, qid: str) -> dict:
    return run(_version(version), _question(qid))


class LiveIn(BaseModel):
    version: str
    question_id: str


@app.post("/api/live")
def live(body: LiveIn, request: Request) -> dict:
    r = run(_version(body.version), _question(body.question_id))
    context = "\n".join(f"[{d}] {doc(d)[2]}" for d in r["context"])
    out = llm.generate(r["question"], context, request.headers.get("x-visitor-id", "")[:64])
    out["fact"] = r["fact"]
    out["states_fact"] = r["fact"].lower() in out["text"].lower() if out["text"] else None
    return out


@app.get("/metrics", response_class=PlainTextResponse)
def metrics() -> str:
    return prometheus()
