"""FastAPI service. Board state is replayed from a list of moves sent by the page; nothing is stored."""

from pathlib import Path

from fastapi import FastAPI, Header
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from lead_desk import __version__, brief, intake, llm, pipeline, rootcause
from lead_desk.data import STAGES, TEAM

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="feature-pipeline-lead-desk", version=__version__)


class Move(BaseModel):
    kind: str = Field(pattern="^(advance|second_reviewer|qa_evidence)$")
    task: str = Field(max_length=8)


class State(BaseModel):
    moves: list[Move] = Field(default_factory=list, max_length=60)
    budget_days: int = Field(12, ge=1, le=60)


class Intake(BaseModel):
    text: str = Field(min_length=3, max_length=1200)
    model: bool = False


class BriefReq(State):
    model: bool = False


class Checks(BaseModel):
    reproduced: bool = False
    cause_named: bool = False
    regression_test: bool = False
    class_searched: bool = False


def replay(moves: list[Move]) -> tuple[list[dict], list[dict]]:
    tasks, log = pipeline.seed(), []
    for m in moves:
        r = pipeline.advance(tasks, m.task) if m.kind == "advance" else pipeline.fix(tasks, m.task, m.kind)
        log.append({"kind": m.kind, "task": m.task, **r})
    return tasks, log


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/board")
def board(s: State):
    tasks, log = replay(s.moves)
    return {
        "stages": STAGES, "tasks": tasks, "log": log[-1] if log else None,
        "load": pipeline.load(tasks), "metrics": pipeline.metrics(tasks),
        "ranked": pipeline.ranked(tasks), "tradeoff": pipeline.tradeoff(tasks, s.budget_days),
        "stuck": pipeline.stuck(tasks), "team": list(TEAM),
        "gates": {t["id"]: pipeline.gate(t, tasks) for t in tasks},
    }


@app.post("/api/intake")
def triage(body: Intake, x_visitor_id: str = Header("")):
    rule = intake.rule_triage(body.text)
    source = {"source": "rules"}
    if body.model:
        try:
            parsed, tier, label = llm.ask(llm.risk_prompt(body.text), x_visitor_id, 120)
            mr = parsed.get("risk") if isinstance(parsed, dict) else None
            source = {"source": "rules+model", "tier": tier, "model": label, "model_said": mr}
            return {**intake.merge(rule, mr), **source}
        except llm.GatewayUnavailable as e:
            source = {"source": "rules", "model_note": f"model not used: {e}"}
    return {**rule, **source}


@app.post("/api/brief")
def weekly_brief(body: BriefReq, x_visitor_id: str = Header("")):
    tasks, _ = replay(body.moves)
    f = brief.facts(tasks)
    out = {k: f[k] for k in ("headline", "risk", "action", "best_next", "all_actions")}
    out["source"] = "rules"
    if body.model:
        try:
            parsed, tier, label = llm.ask(llm.brief_prompt(f), x_visitor_id, 300)
            ok, why = brief.validate(f, parsed if isinstance(parsed, dict) else {})
            if ok:
                out.update({k: parsed[k] for k in ("headline", "risk", "action")})
                out.update({"source": "model", "tier": tier, "model": label})
            else:
                out["model_note"] = f"model wording rejected: {why}"
        except llm.GatewayUnavailable as e:
            out["model_note"] = f"model not used: {e}"
    return out


@app.post("/api/rootcause")
def root_cause(c: Checks):
    return rootcause.review(c.model_dump())


@app.get("/api/bugs")
def bugs():
    return {"past": rootcause.past(), "checks": [{"key": k, "label": lbl} for k, lbl in rootcause.CHECKS]}
