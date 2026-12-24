import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import access, audit, contract, evaluate, grounding
from .embed import MODEL
from .index import index, matter

STATIC = Path(__file__).parent / "static"
Role = Literal["review_attorney", "contract_reviewer", "outside_expert"]
Snapshot = Literal["before_delivery", "after_delivery"]


@asynccontextmanager
async def lifespan(_app):
    threading.Thread(target=evaluate.report, daemon=True).start()
    yield


app = FastAPI(title="Governed matter retrieval", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def no_shared_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    role: Role = "review_attorney"
    mode: Literal["bm25", "vector", "hybrid", "hybrid_graph"] = "hybrid_graph"
    chunking: Literal["fixed", "paragraph", "sentence"] = "paragraph"
    snapshot: Snapshot = "before_delivery"
    include_superseded: bool = False


class Draft(BaseModel):
    draft: str = Field(min_length=3, max_length=3000)
    role: Role = "review_attorney"
    snapshot: Snapshot = "before_delivery"


Session = Header(default="anonymous", max_length=64, alias="X-Session")


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/meta")
def meta():
    return {
        "matter": matter()["matter"],
        "roles": {k: v["label"] for k, v in access.ROLES.items()},
        "model": MODEL,
    }


@app.post("/api/ask")
def ask(body: Ask, session: str = Session):
    ix = index(body.snapshot, body.chunking)
    result = ix.search(body.question, body.role, body.mode, 5, body.include_superseded)
    entry = audit.record(
        session,
        {
            "action": "retrieve",
            "role": body.role,
            "question": body.question,
            "returned": [p["doc_id"] for p in result["passages"]],
            "withheld": result["withheld"],
        },
    )
    rules = access.ROLES[body.role]
    result["memory"] = {
        "working": {
            "passages": len(result["passages"]),
            "words": sum(len(p["text"].split()) for p in result["passages"]),
        },
        "episodic": [e["question"] for e in audit.entries(session) if e["action"] == "retrieve"][-4:-1],
        "semantic": ix.facts(body.role, result["entities"]),
        "procedural": [
            "Matter: " + ", ".join(rules["matters"]),
            "Privilege tags allowed: " + ", ".join(rules["privilege"]),
            "Confidentiality allowed: " + ", ".join(rules["confidentiality"]),
            "Document types allowed: " + ", ".join(rules["doc_types"]),
        ],
    }
    result["audit_hash"] = entry["hash"]
    return result


@app.get("/api/sources")
def sources(snapshot: Snapshot = "before_delivery", role: Role = "review_attorney"):
    ix = index(snapshot, "paragraph")
    readable = [d for d in ix.documents() if access.may_see(role, d)]
    ids = {d["doc_id"] for d in readable}
    for d in readable:
        d["redacted"] = ix.redactions.get(d["doc_id"], [])
    review = role == "review_attorney"
    return {
        "documents": readable,
        "withheld": len(ix.documents()) - len(ids),
        "quarantine": ix.quarantine if review else [],
        "contract": contract.load("document"),
        "pending_delivery": snapshot == "before_delivery",
    }


@app.get("/api/evaluate")
def evaluation():
    return evaluate.report()


@app.post("/api/check")
def check(body: Draft, session: str = Session):
    documents = {
        d["doc_id"]: d
        for d in index(body.snapshot, "paragraph").documents()
        if access.may_see(body.role, d)
    }
    result = grounding.check(body.draft, documents)
    audit.record(session, {"action": "check-draft", "role": body.role, "unsupported": result["unsupported"]})
    return result


@app.get("/api/audit")
def audit_log(session: str = Session):
    log = audit.entries(session)
    return {"entries": log, "broken_at": audit.verify(log)}


@app.post("/api/audit/tamper")
def tamper(session: str = Session):
    """Edits a copy, so the stored log stays intact."""
    log = audit.entries(session)
    if log:
        log[0]["role"] = "someone_else"
    return {"entries": log, "broken_at": audit.verify(log)}
