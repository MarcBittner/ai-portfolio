from __future__ import annotations

import os
import threading
import urllib.request
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from . import target
from .agent import PROFILES, Memory, Run, agent
from .eval import evaluate
from .extract import spec_json
from .llm import gateway_chat

app = FastAPI(title="self-healing-scraper-agent")
STATIC = Path(__file__).parent / "static"
_lock = threading.Lock()
_mem: OrderedDict[str, Memory] = OrderedDict()
_runs: OrderedDict[str, dict] = OrderedDict()
_eval_cache: dict = {}
CAP = 300


def _self_url() -> str:
    return os.environ.get("SELF_URL") or f"http://127.0.0.1:{os.environ.get('PORT', '8080')}"


def http_fetcher(goal: str, variant: str, profile: str) -> tuple[int, str]:
    req = urllib.request.Request(f"{_self_url()}/target/{goal}/{variant}",
                                 headers={"user-agent": PROFILES[profile]})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status, r.read().decode()


def _memory(session: str) -> Memory:
    with _lock:
        if session not in _mem:
            _mem[session] = Memory()
            while len(_mem) > CAP:
                _mem.popitem(last=False)
        _mem.move_to_end(session)
        return _mem[session]


def _visitor(request: Request) -> str:
    return (request.headers.get("x-forwarded-for", "").split(",")[0].strip()
            or (request.client.host if request.client else ""))


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/", response_class=HTMLResponse)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta() -> dict:
    return {"gateway": bool(os.environ.get("LLM_GATEWAY_URL")), "variants": target.VARIANTS,
            "goals": {k: {"title": v["title"], "goal": v["goal"], "fields": list(v["fields"]),
                          "protected": bool(v.get("protected"))} for k, v in target.GOALS.items()}}


@app.get("/target/{goal}/{variant}", response_class=HTMLResponse)
def page(goal: str, variant: str, request: Request) -> HTMLResponse:
    if goal not in target.GOALS or variant not in target.VARIANTS:
        raise HTTPException(404, "unknown page")
    status, body = target.render(goal, variant, request.headers.get("user-agent", ""))
    return HTMLResponse(body, status_code=status)


class NewRun(BaseModel):
    session: str
    goal: str
    variant: str


@app.post("/api/runs")
def new_run(body: NewRun, request: Request) -> dict:
    if body.goal not in target.GOALS or body.variant not in target.VARIANTS:
        raise HTTPException(422, "unknown goal or variant")
    visitor = _visitor(request) + "/" + body.session[:24]
    run = Run(body.goal, body.variant, _memory(body.session), fetch=http_fetcher,
              llm=lambda system, prompt: gateway_chat(system, prompt, visitor))
    rid = uuid.uuid4().hex[:12]
    with _lock:
        _runs[rid] = {"run": run, "gen": agent(run), "done": False, "lock": threading.Lock()}
        while len(_runs) > CAP:
            _runs.popitem(last=False)
    return {"id": rid}


def _get(rid: str) -> dict:
    r = _runs.get(rid)
    if not r:
        raise HTTPException(404, "unknown run")
    return r


@app.post("/api/runs/{rid}/step")
def step(rid: str, force: bool = False) -> dict:
    r = _get(rid)
    if r["run"].paused and not force:
        return {"paused": True}
    with r["lock"]:
        if r["done"]:
            return {"done": True}
        try:
            ev = next(r["gen"])
        except StopIteration:
            r["done"] = True
            return {"done": True}
    if ev["kind"] == "result":
        r["done"] = True
    return {"event": ev, "paused": r["run"].paused}


@app.post("/api/runs/{rid}/pause")
def pause(rid: str) -> dict:
    _get(rid)["run"].paused = True
    return {"paused": True}


@app.post("/api/runs/{rid}/resume")
def resume(rid: str) -> dict:
    _get(rid)["run"].paused = False
    return {"paused": False}


class Override(BaseModel):
    spec: dict


@app.post("/api/runs/{rid}/override")
def override(rid: str, body: Override) -> dict:
    r = _get(rid)
    spec = body.spec
    if not isinstance(spec.get("rows"), str) or not isinstance(spec.get("fields"), dict):
        raise HTTPException(422, "spec needs 'rows' and 'fields'")
    r["run"].mem.override[r["run"].goal] = {"rows": spec["rows"], "fields": spec["fields"],
                         "normalize": spec.get("normalize", {})}
    return {"queued": True}


@app.get("/api/memory")
def memory(session: str) -> dict:
    m = _memory(session)
    return {"cache": {g: {"version": c["version"], "profile": c["profile"], "spec": spec_json(c["spec"])}
                      for g, c in m.cache.items()}, "repairs": m.repairs}


@app.post("/api/reset")
def reset(session: str) -> dict:
    with _lock:
        _mem.pop(session, None)
    return {"ok": True}


@app.get("/api/eval")
def eval_report() -> dict:
    if not _eval_cache:
        _eval_cache.update(evaluate())
    return _eval_cache
