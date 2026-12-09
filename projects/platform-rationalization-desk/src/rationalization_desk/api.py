"""FastAPI service over the synthetic platform portfolio."""

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from rationalization_desk import __version__, catalog, llm, plan

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="platform-rationalization-desk", version=__version__)


class PlanReq(BaseModel):
    retire: list[str] = Field(max_length=12)
    model: bool = False


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/portfolio")
def portfolio():
    cards = catalog.scorecards()
    return {"platforms": cards, "targets": {"availability": catalog.AVAILABILITY_TARGET,
            "cfr": catalog.CFR_TARGET}, "meeting": sum(c["meets_targets"] for c in cards),
            "spend_k": sum(c["cost_k"] for c in cards), "groups": catalog.groups(),
            "ai_policy": [catalog.ai_change_policy(p) for p in catalog.PLATFORMS]}


@app.get("/api/plan")
def plan_defaults():
    return {"proposed": plan.PROPOSED, "cfo_ask": plan.CFO_ASK, "budget_k": plan.MIGRATION_BUDGET_K}


@app.post("/api/plan")
def evaluate(req: PlanReq, x_visitor_id: str = Header(default="")):
    unknown = [i for i in req.retire if i not in catalog.BY_ID]
    if unknown:
        raise HTTPException(422, f"unknown platform {unknown[0]}")
    ev = plan.evaluate(req.retire)
    rules = plan.rules_note(ev)
    out = {**ev, "note": rules, "source": "rules", "status": "written by code"}
    if req.model and ev["retire"]:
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
                           status="model wording, numbers and platform ids checked against the plan")
    return out


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
