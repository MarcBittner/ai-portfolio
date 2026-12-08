from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel

from . import mcp, router, traffic
from .engine import Engine
from .providers import BY_ID, CATALOGUE

STATIC = Path(__file__).parent / "static"


class Msg(BaseModel):
    role: str
    content: str


class ChatReq(BaseModel):
    model: str = "auto"
    messages: list[Msg]
    objective: str = "balanced"
    live: bool | None = None


class Fail(BaseModel):
    provider: str
    failing: bool


def create_app(live: bool | None = None) -> FastAPI:
    engine = Engine(live=bool(os.environ.get("LLM_GATEWAY_URL")) if live is None else live)
    app = FastAPI(title="llm-inference-router", version="0.1.0")
    app.state.engine = engine

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "live_text": engine.live}

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return (STATIC / "index.html").read_text()

    @app.get("/v1/models")
    def models() -> dict:
        return {
            "object": "list",
            "data": [{"id": "auto", "object": "model", "owned_by": "router"}]
            + [{"id": p.id, "object": "model", "owned_by": p.cloud} for p in CATALOGUE],
        }

    @app.post("/v1/chat/completions")
    def chat(req: ChatReq, request: Request) -> Response:
        user = [m.content for m in req.messages if m.role == "user"]
        if not user:
            return JSONResponse({"error": {"message": "no user message"}}, 400)
        system = "\n".join(m.content for m in req.messages if m.role == "system")
        if req.model != "auto" and req.model not in BY_ID:
            return JSONResponse({"error": {"message": f"unknown model {req.model}"}}, 404)
        if req.objective not in router.OBJECTIVES:
            return JSONResponse({"error": {"message": f"unknown objective {req.objective}"}}, 400)
        visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
        rec = engine.handle(user[-1], system, req.objective, req.live, visitor)
        meta = {
            k: rec.get(k)
            for k in ("id", "outcome", "task", "provider", "cost_usd", "latency_ms", "cached", "attempts", "policy")
        }
        if rec["outcome"] == "blocked":
            return JSONResponse(
                {
                    "error": {
                        "message": rec["policy"]["reason"],
                        "type": "policy_violation",
                        "code": rec["policy"]["rule"],
                    },
                    "x_router": meta,
                },
                422,
            )
        if rec["outcome"] == "failed":
            return JSONResponse(
                {"error": {"message": "all providers failed", "type": "upstream"}, "x_router": meta}, 502
            )
        ans = rec.get("answer") or {}
        return JSONResponse(
            {
                "id": f"rtr-{rec['id']}",
                "object": "chat.completion",
                "model": rec["provider"],
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": ans.get("text", "")},
                    }
                ],
                "usage": {"prompt_tokens": rec["tokens_in"], "completion_tokens": 0, "total_tokens": rec["tokens_in"]},
                "x_router": meta,
                "x_answer_tier": ans.get("tier"),
                "x_answer_label": ans.get("label"),
            }
        )

    @app.get("/api/samples")
    def samples() -> dict:
        return {
            "samples": traffic.SAMPLES,
            "system": traffic.SYSTEM,
            "objectives": list(router.OBJECTIVES),
            "providers": [p.id for p in CATALOGUE],
        }

    @app.get("/api/log")
    def log() -> dict:
        return {"log": [{k: v for k, v in r.items() if k != "snapshot"} for r in reversed(engine.log)]}

    @app.get("/api/decision/{did}")
    def decision(did: int) -> dict:
        rec = next((r for r in engine.log if r["id"] == did), None)
        if rec is None:
            raise HTTPException(404, "no such decision")
        return {"decision": {k: v for k, v in rec.items() if k != "snapshot"}, "replay": engine.replay(did)}

    @app.get("/api/stats")
    def stats() -> dict:
        return engine.stats()

    @app.get("/api/benchmark")
    def benchmark_get() -> dict:
        return engine.bench

    @app.post("/api/benchmark/run")
    def benchmark_run(seed: int = 0) -> dict:
        return engine.run_benchmark(seed)

    @app.post("/api/failure")
    def failure(f: Fail) -> dict:
        try:
            engine.set_failing(f.provider, f.failing)
        except KeyError:
            raise HTTPException(404, "unknown provider") from None
        return {"providers": engine.stats()["providers"]}

    @app.post("/api/replay-stream")
    def replay_stream(n: int = 40, seed: int = 1) -> dict:
        n = max(1, min(n, 200))
        for item in traffic.stream(n, seed):
            engine.handle(item["prompt"], item["system"], "balanced", live=False)
        return engine.stats()

    @app.post("/api/reset")
    def reset() -> dict:
        engine.reset()
        return {"ok": True}

    @app.post("/mcp")
    async def mcp_endpoint(request: Request) -> Response:
        msg = await request.json()
        if isinstance(msg, list):
            out = [r for m in msg if (r := mcp.handle(engine, m)) is not None]
            return JSONResponse(out) if out else Response(status_code=202)
        out = mcp.handle(engine, msg)
        return JSONResponse(out) if out else Response(status_code=202)

    return app


app = create_app()
