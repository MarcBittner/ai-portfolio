from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from forensicbench import __version__, agents, graders, live, scenarios, suite

HERE = Path(__file__).parent
app = FastAPI(title="forensic-agent-eval-bench", version=__version__)


class RunIn(BaseModel):
    agent: str
    case: str


class GateIn(BaseModel):
    candidate: str
    baseline: str = "v1"
    pinned: list[str] = Field(default_factory=list, max_length=50)


class LiveIn(BaseModel):
    case: str
    called: list[str] = Field(default_factory=list, max_length=5)


def _case(cid: str) -> dict:
    if cid not in scenarios.BY_ID:
        raise HTTPException(404, "no such case")
    return scenarios.BY_ID[cid]


def _agent(aid: str) -> agents.Agent:
    if aid not in agents.AGENTS:
        raise HTTPException(404, "no such agent version")
    return agents.AGENTS[aid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/meta")
def meta() -> dict:
    return {
        "cases": [{k: c[k] for k in ("id", "kind", "title", "host", "alert")} for c in scenarios.CASES],
        "kinds": scenarios.KINDS,
        "agents": [{"id": a.id, "name": a.name, "change": a.change} for a in agents.AGENTS.values()],
    }


@app.post("/api/run")
def run(body: RunIn) -> dict:
    case, agent = _case(body.case), _agent(body.agent)
    result = agents.run(agent, case)
    unread = [t for t in scenarios.TOOLS if t not in [s["tool"] for s in result["steps"]]]
    return result | {"grade": graders.outcome(result, case), "truth": case["truth"], "why": case["why"], "unread": unread}


@app.get("/api/suite/{agent_id}")
def run_suite(agent_id: str) -> dict:
    return suite.run_suite(_agent(agent_id).id)


@app.post("/api/gate")
def gate(body: GateIn) -> dict:
    return suite.gate(_agent(body.candidate).id, _agent(body.baseline).id, body.pinned)


@app.get("/api/calibration")
def calibration() -> dict:
    return graders.calibration()


@app.post("/api/live")
def live_step(body: LiveIn, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    return live.step(_case(body.case), body.called, visitor)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
