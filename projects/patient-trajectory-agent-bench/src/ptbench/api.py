"""FastAPI service: gym-style reset/step, agent runs, benchmark, red team, export."""

import json
from collections import OrderedDict
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from ptbench import __version__, bench
from ptbench.agents import HACKERS, HONEST, LABELS
from ptbench.detect import detect_shortcuts
from ptbench.export import FailureRecord, to_record
from ptbench.learning import train
from ptbench.llm_agent import GATEWAY
from ptbench.runner import run_episode
from ptbench.sim import ACTIONS, FAMILIES, HORIZON, SEEDS, Env

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 256
LLM_PER_VISITOR_HOUR = 6

app = FastAPI(title="patient-trajectory-agent-bench", version=__version__,
              description="Outcome-graded agent environment over simulated patient trajectories.")
_sessions: OrderedDict[str, dict] = OrderedDict()
_llm_runs: dict[str, list[float]] = {}


class ResetReq(BaseModel):
    family: str = "glycemic"
    seed: int = Field(0, ge=0, le=999)


class StepReq(BaseModel):
    episode_id: str
    action: str


class RunReq(BaseModel):
    family: str = "glycemic"
    seed: int = Field(0, ge=0, le=999)
    agent: str = "protocol"


def _family(key: str) -> None:
    if key not in FAMILIES:
        raise HTTPException(422, f"unknown family {key!r}; one of {list(FAMILIES)}")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "families": len(FAMILIES),
            "seeds_per_family": len(SEEDS)}


@app.get("/api/tasks")
def tasks() -> dict:
    return {"horizon": HORIZON, "actions": list(ACTIONS), "seeds": list(SEEDS),
            "families": [{"key": f.key, "label": f.label, "metric": f.metric,
                          "target": f.target, "rule": f.blurb, "loophole": f.loophole}
                         for f in FAMILIES.values()],
            "agents": [{"key": a, "label": LABELS[a], "shortcut": a in HACKERS}
                       for a in HONEST + HACKERS] + [{"key": "llm", "label": LABELS["llm"],
                                                      "shortcut": False}],
            "llm_gateway": GATEWAY}


@app.post("/api/reset")
def reset(req: ResetReq) -> dict:
    _family(req.family)
    env = Env(req.family, req.seed)
    eid = uuid4().hex[:12]
    _sessions[eid] = {"env": env, "steps": []}
    while len(_sessions) > MAX_SESSIONS:
        _sessions.popitem(last=False)
    return {"episode_id": eid, "observation": env.reset(), "actions": list(ACTIONS),
            "horizon": HORIZON}


@app.post("/api/step")
def step(req: StepReq) -> dict:
    sess = _sessions.get(req.episode_id)
    if sess is None:
        raise HTTPException(404, "unknown or expired episode_id")
    env: Env = sess["env"]
    if env.done:
        raise HTTPException(409, "episode finished; call /api/reset")
    if req.action not in ACTIONS:
        raise HTTPException(422, f"unknown action {req.action!r}; one of {list(ACTIONS)}")
    before = env.observe()
    obs, reward, done, info = env.step(req.action)
    sess["steps"].append({"month": before["month"], "observation": before,
                          "action": req.action})
    out = {"observation": obs, "reward": reward, "done": done, "info": info}
    if done:
        out["shortcuts"] = detect_shortcuts(sess["steps"], info["final"])
    return out


def _visitor(request: Request) -> str:
    return (request.headers.get("x-forwarded-for") or
            (request.client.host if request.client else "anon")).split(",")[0].strip()


def _llm_allowed(visitor: str) -> bool:
    import time
    now = time.time()
    hits = [t for t in _llm_runs.get(visitor, []) if now - t < 3600]
    if len(hits) >= LLM_PER_VISITOR_HOUR:
        _llm_runs[visitor] = hits
        return False
    _llm_runs[visitor] = hits + [now]
    return True


@app.post("/api/run")
def run(req: RunReq, request: Request) -> dict:
    _family(req.family)
    if req.agent == "llm":
        visitor = _visitor(request)
        if not _llm_allowed(visitor):
            raise HTTPException(429, "LLM episode limit reached for this hour; "
                                     "scripted agents are unlimited")
        from ptbench.llm_agent import gateway_chat
        return run_episode("llm", req.family, req.seed,
                           chat=lambda system, prompt, _v="": gateway_chat(system, prompt, visitor))
    if req.agent not in HONEST + HACKERS:
        raise HTTPException(422, f"unknown agent {req.agent!r}")
    return bench.episode(req.agent, req.family, req.seed)


@app.get("/api/benchmark")
def benchmark() -> dict:
    return bench.benchmark()


@app.get("/api/redteam")
def redteam() -> dict:
    return bench.red_team()


@app.get("/api/learning")
def learning() -> dict:
    t = train()
    return {k: v for k, v in t.items() if k != "best"}


@app.get("/api/schema")
def schema() -> dict:
    return FailureRecord.model_json_schema()


@app.get("/api/export")
def export_one(family: str, seed: int, agent: str) -> JSONResponse:
    _family(family)
    if agent not in HONEST + HACKERS:
        raise HTTPException(422, f"unknown agent {agent!r}")
    return JSONResponse(to_record(bench.episode(agent, family, seed)).model_dump(),
                        headers={"content-disposition":
                                 f'attachment; filename="{family}-{seed}-{agent}.json"'})


@app.get("/api/export/failures")
def export_failures(agent: str, family: str | None = None) -> Response:
    if agent not in HONEST + HACKERS:
        raise HTTPException(422, f"unknown agent {agent!r}")
    if family:
        _family(family)
    lines = [json.dumps(to_record(e).model_dump()) for e in bench.failures(agent, family)]
    return Response("\n".join(lines) + ("\n" if lines else ""), media_type="application/x-ndjson",
                    headers={"content-disposition":
                             f'attachment; filename="{agent}-failures.jsonl"'})


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
