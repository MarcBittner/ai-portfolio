"""FastAPI service over the synthetic marketplace. Nothing is stored."""

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from rrdesk import __version__, data, evaluate, llm, plan

app = FastAPI(title="marketplace-rebuild-or-refactor-desk", version=__version__)


class Capacity(BaseModel):
    engineers: int = Field(default=data.ENGINEERS, ge=8, le=200)
    share: float = Field(default=data.PLATFORM_SHARE, ge=0.1, le=0.6)


class NoteRef(BaseModel):
    area: str
    index: int = Field(ge=0, le=9)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/plan")
def get_plan(engineers: int = Query(data.ENGINEERS, ge=8, le=200),
             share: float = Query(data.PLATFORM_SHARE, ge=0.1, le=0.6)):
    return plan.plan(engineers, share)


@app.post("/api/read-note")
def read_note(req: NoteRef, x_visitor_id: str = Header(default="")):
    area = data.BY_ID.get(req.area)
    if not area or req.index >= len(area["notes"]):
        raise HTTPException(404, "unknown note")
    try:
        return {"ran": True, **llm.read_note(area["notes"][req.index], x_visitor_id)}
    except llm.GatewayUnavailable as e:
        return {"ran": False, "why": str(e)}


@app.post("/api/memo")
def memo(req: Capacity, x_visitor_id: str = Header(default="")):
    p = plan.plan(req.engineers, req.share)
    facts = plan.memo_facts(p)
    out = {"memo": facts, "source": "code", "status": "written by code"}
    try:
        m = llm.memo(facts, not p["approved"], x_visitor_id)
    except llm.GatewayUnavailable as e:
        out["status"] = f"model unavailable ({e}); showing the code-written memo"
        return out
    if m["problems"]:
        out.update(status="model wording rejected by the checks; showing the code-written memo",
                   rejected=m["problems"], model=m["model"])
    else:
        out.update(memo=m["text"], source="model", model=m["model"],
                   status="model wording, numbers checked against the plan")
    return out


@app.get("/api/eval")
def run_eval():
    return evaluate.run()


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
