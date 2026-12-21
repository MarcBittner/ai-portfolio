"""FastAPI service over the synthetic AI and automation release portfolio."""

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from change_desk import __version__, catalog, llm, plan

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="ai-automation-change-control-desk", version=__version__)


class PlanReq(BaseModel):
    promote: list[str] = Field(max_length=12)
    model: bool = False


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/solutions")
def solutions():
    cards = catalog.solution_cards()
    return {"solutions": cards, "ready": sum(c["status"] == "ready" for c in cards),
            "approvals": catalog.APPROVALS,
            "limits": {"coverage": catalog.MIN_COVERAGE, "eval": catalog.MIN_EVAL,
                       "slots": catalog.CHANGE_SLOTS, "support_hours_week": catalog.SUPPORT_HOURS_WEEK}}


@app.get("/api/live")
def live():
    cards = catalog.live_cards()
    return {"live": cards, "flagged": sum(bool(c["flags"]) for c in cards)}


@app.get("/api/plan")
def plan_defaults():
    return {"proposed": plan.PROPOSED, "ask": plan.ASK_ALL}


@app.post("/api/plan")
def evaluate(req: PlanReq, x_visitor_id: str = Header(default="")):
    unknown = [i for i in req.promote if i not in catalog.BY_ID]
    if unknown:
        raise HTTPException(422, f"unknown solution {unknown[0]}")
    ev = plan.evaluate(req.promote)
    rules = plan.rules_note(ev)
    out = {**ev, "note": rules, "source": "rules", "status": "written by code"}
    if req.model and ev["promote"]:
        try:
            m = llm.note(rules, ev, set(catalog.BY_ID), x_visitor_id)
        except llm.GatewayUnavailable as e:
            out["status"] = f"model unavailable ({e}); showing the code-written note"
        else:
            out.update(tier=m["tier"], label=m["label"])
            if m["problems"]:
                out.update(status="model wording rejected by the checks", rejected=m["problems"],
                           rejected_text=m["text"])
            else:
                out.update(note=m["text"], source="model",
                           status="model wording, numbers and solution ids checked against the plan")
    return out


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
