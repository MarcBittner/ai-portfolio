from collections import OrderedDict
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, llm, planner, scenario
from .catalog import MODELS, VENDORS
from .export import router_yaml
from .sim import BASE_TPM_M, Policy, Scenario, simulate

app = FastAPI(title="LLM gateway surge lab")
STATIC = Path(__file__).parent / "static"
PROPOSALS: OrderedDict[str, dict] = OrderedDict()
AUDIT: list[dict] = []


class ScenarioIn(BaseModel):
    surge: float = Field(1.0, ge=1, le=15)
    agent_share: float = Field(0.2, ge=0.05, le=0.8)
    outage_vendor: str = ""
    outage_minute: int = Field(20, ge=0, le=59)
    outage_minutes: int = Field(15, ge=1, le=60)


class PolicyIn(BaseModel):
    routing: str = Field("cheapest", pattern="^(cheapest|fastest|headroom)$")
    fallback: bool = True
    cache: str = Field("exact", pattern="^(off|exact|prefix)$")
    priority_queue: bool = False
    reserved_capacity: float = Field(1.0, ge=1, le=planner.MAX_RESERVED)
    downshift_agent: bool = False


class RunIn(BaseModel):
    scenario: ScenarioIn = ScenarioIn()
    policy: PolicyIn = PolicyIn()


class ProposeIn(RunIn):
    use_model: bool = True


class CheckIn(RunIn):
    changes: dict


class TextIn(BaseModel):
    text: str = Field(min_length=3, max_length=300)
    use_model: bool = True


def _objects(body: RunIn) -> tuple[Scenario, Policy]:
    if body.scenario.outage_vendor not in ("", *VENDORS):
        raise HTTPException(422, "unknown vendor")
    return Scenario(**body.scenario.model_dump()), Policy(**body.policy.model_dump())


def _visitor(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[-1].strip() or (request.client.host if request.client else "")


def _keep(result: dict) -> dict:
    pid = uuid4().hex[:8]
    PROPOSALS[pid] = result
    while len(PROPOSALS) > 200:
        PROPOSALS.popitem(last=False)
    return {**result, "id": pid}


@app.get("/health")
def health():
    return {"ok": True, "gateway_configured": llm.available()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/catalog")
def catalog():
    return {"vendors": list(VENDORS), "models": [asdict(m) for m in MODELS],
            "base_tokens_per_minute_m": BASE_TPM_M}


@app.post("/api/simulate")
def run(body: RunIn):
    return simulate(*_objects(body))


@app.post("/api/propose")
def propose(body: ProposeIn, request: Request):
    sc, policy = _objects(body)
    return _keep(planner.propose(sc, policy, body.use_model, _visitor(request)))


@app.post("/api/check")
def check(body: CheckIn):
    sc, policy = _objects(body)
    result = planner.judge(sc, policy, body.changes)
    return _keep({**result, "reason": "Typed in by a person.", "source": "person", "tier": "-",
                  "label": "manual change", "note": "", "raw": ""})


@app.post("/api/approve/{pid}")
def approve(pid: str):
    result = PROPOSALS.get(pid)
    if result is None:
        raise HTTPException(404, "unknown or expired proposal")
    if result["verdict"] != "passed":
        raise HTTPException(409, "blocked proposals cannot be approved: "
                            + "; ".join(result["blocks"]))
    entry = {"id": pid, "source": result["source"], "changes": result["changes"],
             "breaches_before": len(result["before"]["breaches"]),
             "breaches_after": len(result["after"]["breaches"])}
    if entry not in AUDIT:
        AUDIT.append(entry)
        del AUDIT[:-50]
    return {"audit": AUDIT[-5:], "config_yaml": router_yaml(result["policy"])}


@app.post("/api/scenario")
def parse(body: TextIn, request: Request):
    out = scenario.parse(body.text, body.use_model, _visitor(request))
    return {**out, "scenario": asdict(out["scenario"])}


@app.get("/api/eval")
def eval_report():
    return evaluate.run()
