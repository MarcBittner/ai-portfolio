"""FastAPI service over the synthetic prototype and dataset portfolio."""

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from p2p_desk import __version__, catalog, llm, plan

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="prototype-to-production-desk", version=__version__)


class PlanReq(BaseModel):
    promote: list[str] = Field(max_length=12)
    model: bool = False


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/prototypes")
def prototypes():
    cards = catalog.prototype_cards()
    return {"prototypes": cards, "ready": sum(c["status"] == "ready" for c in cards),
            "capacity_hours_week": catalog.SUPPORT_HOURS_WEEK,
            "hours_saved_week": sum(c["hours_saved_week"] for c in cards)}


@app.get("/api/datasets")
def datasets():
    cards = catalog.dataset_cards()
    return {"datasets": cards, "certified": sum(c["certified"] for c in cards),
            "limits": {"stale_days": catalog.MAX_STALE_DAYS, "completeness": catalog.MIN_COMPLETENESS}}


@app.get("/api/plan")
def plan_defaults():
    return {"proposed": plan.PROPOSED, "ask": plan.ASK_ALL_HIGH_VALUE}


@app.post("/api/plan")
def evaluate(req: PlanReq, x_visitor_id: str = Header(default="")):
    unknown = [i for i in req.promote if i not in catalog.PR_BY_ID]
    if unknown:
        raise HTTPException(422, f"unknown prototype {unknown[0]}")
    ev = plan.evaluate(req.promote)
    rules = plan.rules_note(ev)
    out = {**ev, "note": rules, "source": "rules", "status": "written by code"}
    if req.model and ev["promote"]:
        try:
            m = llm.note(rules, ev, set(catalog.PR_BY_ID), x_visitor_id)
        except llm.GatewayUnavailable as e:
            out["status"] = f"model unavailable ({e}); showing the code-written note"
        else:
            out.update(tier=m["tier"], label=m["label"])
            if m["problems"]:
                out.update(status="model wording rejected by the checks", rejected=m["problems"],
                           rejected_text=m["text"])
            else:
                out.update(note=m["text"], source="model",
                           status="model wording, numbers and prototype ids checked against the plan")
    return out


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
