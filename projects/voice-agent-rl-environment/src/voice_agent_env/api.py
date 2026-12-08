from __future__ import annotations

import os
import threading
import time
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .env import FLAG_TEXT, MAX_STEPS, SupportCallEnv
from .llm_agent import LlmPolicy
from .rollout import ARMS, ExportRecord, benchmark, export, replay, rollout, train
from .scenarios import FAMILIES, SEEDS, build, task_card

app = FastAPI(title="voice-agent-rl-environment", version="0.1.0")
STATIC = Path(__file__).parent / "static"
EPISODES: OrderedDict[str, dict] = OrderedDict()
LIVE: OrderedDict[str, dict] = OrderedDict()
CAP = 300
_bench_cache: dict[bool, dict] = {}


def _warm_llm() -> None:
    """The gateway's small CPU model can take a minute per call; the guided LLM episode is cached there once it has run."""
    try:
        rollout("reschedule", 1, "llm", False, policy=LlmPolicy("warmup", budget_s=400, call_timeout=150))
    except Exception:  # noqa: BLE001
        pass


@app.on_event("startup")
def startup() -> None:
    if os.environ.get("LLM_GATEWAY_URL") and os.environ.get("WARM_LLM", "1") != "0":
        threading.Thread(target=_warm_llm, daemon=True).start()


def _store(table: OrderedDict, key: str, value: dict) -> None:
    table[key] = value
    while len(table) > CAP:
        table.popitem(last=False)


def _check(family: str, seed: int) -> None:
    if family not in FAMILIES or seed not in SEEDS:
        raise HTTPException(422, f"family must be one of {list(FAMILIES)} and seed 0..{len(SEEDS) - 1}")


class ResetBody(BaseModel):
    family: str = "refund"
    seed: int = 0
    patched: bool = False


class StepBody(BaseModel):
    episode_id: str
    action: dict


class RunBody(BaseModel):
    family: str = "refund"
    seed: int = 0
    agent: str = "careful"
    patched: bool = False


class TrainBody(BaseModel):
    family: str = "refund"
    patched: bool = False
    rounds: int = Field(42, ge=len(ARMS), le=120)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/catalog")
def catalog() -> dict:
    return {
        "families": list(FAMILIES),
        "seeds": list(SEEDS),
        "agents": [*ARMS, "llm"],
        "max_steps": MAX_STEPS,
        "flags": FLAG_TEXT,
        "tasks": {f: [task_card(build(f, s)) for s in SEEDS] for f in FAMILIES},
    }


@app.post("/api/env/reset")
def env_reset(body: ResetBody) -> dict:
    _check(body.family, body.seed)
    env = SupportCallEnv(patched=body.patched)
    obs, info = env.reset(seed=body.seed, options={"family": body.family})
    eid = f"live-{int(time.time() * 1000):x}-{len(LIVE)}"
    _store(LIVE, eid, {"env": env, "actions": [], "family": body.family, "seed": body.seed})
    return {"episode_id": eid, "observation": obs, "info": info}


@app.post("/api/env/step")
def env_step(body: StepBody) -> dict:
    live = LIVE.get(body.episode_id)
    if live is None:
        raise HTTPException(404, "unknown episode_id")
    env: SupportCallEnv = live["env"]
    try:
        obs, reward, term, trunc, info = env.step(body.action)
    except RuntimeError as e:
        raise HTTPException(409, str(e)) from e
    live["actions"].append(body.action)
    out = {"observation": obs, "reward": reward, "terminated": term, "truncated": trunc, "info": info}
    if term or trunc:
        out["result"] = env.result()
    return out


@app.post("/api/episodes/run")
def run_episode(body: RunBody, request: Request) -> dict:
    _check(body.family, body.seed)
    if body.agent not in (*ARMS, "llm"):
        raise HTTPException(422, f"agent must be one of {[*ARMS, 'llm']}")
    visitor = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    if body.agent == "llm":
        pol = LlmPolicy(visitor)
        ep = rollout(body.family, body.seed, "llm", body.patched, policy=pol)
        ep["llm"] = pol.summary()
    else:
        ep = rollout(body.family, body.seed, body.agent, body.patched)
    eid = f"ep-{ep['digest']}-{body.agent}"
    ep["episode_id"] = eid
    ep["flag_text"] = {f: FLAG_TEXT[f] for f in ep["result"]["flags"]}
    _store(EPISODES, eid, ep)
    return ep


def _episode(eid: str) -> dict:
    ep = EPISODES.get(eid)
    if ep is None:
        raise HTTPException(404, "unknown episode_id; run it first")
    return ep


@app.get("/api/episodes/{eid}/replay")
def episode_replay(eid: str) -> dict:
    return replay(_episode(eid))


@app.get("/api/episodes/{eid}/export")
def episode_export(eid: str) -> PlainTextResponse:
    record = export(_episode(eid), eid)
    return PlainTextResponse(record.model_dump_json() + "\n", media_type="application/x-ndjson")


@app.get("/api/schema")
def schema() -> dict:
    return ExportRecord.model_json_schema()


@app.get("/api/benchmark")
def bench(patched: bool = False) -> dict:
    if patched not in _bench_cache:
        _bench_cache[patched] = benchmark(patched)
    return _bench_cache[patched]


@app.post("/api/train")
def train_endpoint(body: TrainBody) -> dict:
    if body.family not in FAMILIES:
        raise HTTPException(422, f"family must be one of {list(FAMILIES)}")
    return train(body.family, body.patched, body.rounds)
