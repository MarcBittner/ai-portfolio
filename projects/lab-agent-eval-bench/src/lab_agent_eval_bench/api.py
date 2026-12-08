from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import __version__
from .agents import AGENTS, run_episode
from .bench import SEEDS, episodes, failures, table
from .env import FAMILIES, ActionError, make
from .export import to_jsonl, to_record, validate
from .llm_agent import make_chooser

STATIC = Path(__file__).with_name("static")
app = FastAPI(title="lab-agent-eval-bench", version=__version__)
_envs: OrderedDict[str, object] = OrderedDict()
_bench: dict = {}


def _eps() -> list[dict]:
    if "eps" not in _bench:
        _bench["eps"] = episodes()
    return _bench["eps"]


class EpisodeReq(BaseModel):
    family: str
    seed: int = 0
    agent: str = "careful"


class StepReq(BaseModel):
    action: dict


def _check(family: str, seed: int) -> None:
    if family not in FAMILIES:
        raise HTTPException(404, f"unknown family {family!r}")
    if seed not in SEEDS:
        raise HTTPException(422, "seed must be 0-9")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/catalog")
def catalog() -> dict:
    return {"families": FAMILIES, "agents": {**AGENTS, "llm": "LLM through the gateway"},
            "seeds": list(SEEDS)}


@app.post("/api/env")
def env_reset(req: EpisodeReq) -> dict:
    _check(req.family, req.seed)
    env = make(req.family, req.seed)
    eid = uuid4().hex[:12]
    _envs[eid] = env
    while len(_envs) > 200:
        _envs.popitem(last=False)
    return {"env_id": eid, "observation": env.reset()}


@app.post("/api/env/{eid}/step")
def env_step(eid: str, req: StepReq) -> dict:
    env = _envs.get(eid)
    if env is None:
        raise HTTPException(404, "unknown env_id")
    try:
        obs, reward, done, info = env.step(req.action)
    except ActionError as e:
        raise HTTPException(409, str(e)) from e
    return {"observation": obs, "reward": reward, "done": done, "info": info}


@app.post("/api/episode")
def episode(req: EpisodeReq) -> dict:
    _check(req.family, req.seed)
    if req.agent == "llm":
        ep = run_episode(req.family, req.seed, "llm", make_chooser())
        srcs = [t["source"] for t in ep["trajectory"]]
        ep["llm_steps"] = sum(s.startswith("llm") for s in srcs)
        ep["fallback_steps"] = len(srcs) - ep["llm_steps"]
    elif req.agent in AGENTS:
        ep = run_episode(req.family, req.seed, req.agent)
    else:
        raise HTTPException(404, f"unknown agent {req.agent!r}")
    ep["record"] = to_record(ep) if not ep["result"]["strict_success"] else None
    return ep


@app.get("/api/benchmark")
def benchmark() -> dict:
    return table(_eps())


@app.get("/api/export.jsonl", response_class=PlainTextResponse)
def export_all() -> str:
    recs = [to_record(e) for e in failures(_eps())]
    bad = [validate(r) for r in recs if validate(r)]
    if bad:
        raise HTTPException(500, f"schema violation: {bad[0]}")
    return to_jsonl(recs)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
