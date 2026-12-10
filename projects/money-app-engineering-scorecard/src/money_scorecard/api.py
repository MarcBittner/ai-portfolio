"""FastAPI service over the synthetic teams and changes. Nothing is stored."""

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from money_scorecard import __version__, gate, llm, teams

app = FastAPI(title="money-app-engineering-scorecard", version=__version__)


class Approvals(BaseModel):
    approvals: list[str] = Field(default=[], max_length=8)
    concerns: int = Field(default=0, ge=0, le=3)


class NoteReq(BaseModel):
    growth: int = 1


def get_change(cid: str) -> dict:
    if cid not in gate.BY_ID:
        raise HTTPException(404, "unknown change")
    return gate.BY_ID[cid]


def check_growth(growth: int) -> int:
    if growth not in teams.GROWTH:
        raise HTTPException(422, f"growth must be one of {teams.GROWTH}")
    return growth


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/teams")
def scorecard(growth: int = 1):
    return teams.scorecard(check_growth(growth))


@app.get("/api/changes")
def changes():
    return {"changes": gate.CHANGES, "approvers": gate.APPROVERS}


@app.post("/api/changes/{cid}/gate")
def run_gate(cid: str, req: Approvals):
    return gate.verdict(get_change(cid), req.approvals, req.concerns)


@app.post("/api/changes/{cid}/model")
def model_read(cid: str, x_visitor_id: str = Header(default="")):
    try:
        return {"ran": True, **llm.review(get_change(cid), x_visitor_id)}
    except llm.GatewayUnavailable as e:
        return {"ran": False, "note": f"model unavailable ({e}); the rules above still apply",
                "findings": [], "rejected": []}


@app.post("/api/note")
def note(req: NoteReq, x_visitor_id: str = Header(default="")):
    facts = teams.facts_note(teams.scorecard(check_growth(req.growth)))
    out = {"note": facts, "source": "code", "status": "written by code"}
    try:
        m = llm.note(facts, x_visitor_id)
    except llm.GatewayUnavailable as e:
        out["status"] = f"model unavailable ({e}); showing the code-written note"
        return out
    out.update(tier=m["tier"], label=m["label"])
    if m["problems"]:
        out.update(status="model wording rejected by the checks; showing the code-written note",
                   rejected=m["problems"])
    else:
        out.update(note=m["text"], source="model", status="model wording, every number checked")
    return out


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
