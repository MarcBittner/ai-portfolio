from __future__ import annotations

import asyncio
import contextlib
import os
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import clips, experiment, fanout, seed
from .ratelimit import TokenBuckets
from .store import make_store

STATIC = Path(__file__).parent / "static"
BIN_S = 10
Kind = Literal["clap", "laugh", "heart", "fire"]


class ReactionIn(BaseModel):
    user_id: str = Field(min_length=1, max_length=40)
    kind: Kind
    event_id: str | None = Field(default=None, min_length=1, max_length=64)
    offset_ms: int | None = Field(default=None, ge=0, le=seed.DURATION_S * 1000)


class ClipIn(BaseModel):
    user_id: str = Field(min_length=1, max_length=40)
    start_s: int = Field(ge=0, le=seed.DURATION_S)
    end_s: int = Field(ge=1, le=seed.DURATION_S)
    label: str = Field(default="", max_length=80)


def build_app(store=None, clock=time.monotonic) -> FastAPI:
    st = store or make_store(os.environ.get("DATABASE_URL"))
    limiter = TokenBuckets(capacity=10, refill_per_s=5, clock=clock)
    hub = fanout.Hub()
    stats_counter = {"accepted": 0, "duplicate": 0, "limited": 0}
    eval_cache: dict = {}

    def bootstrap() -> None:
        now = time.time()
        if st.get_room(seed.ROOM_ID) is None:
            st.ensure_room(seed.ROOM_ID, "Friday open mic (replay)", now - seed.DURATION_S, seed.DURATION_S)
            st.bulk_reactions(seed.reactions())
        st.ensure_room(seed.LIVE_ID, "Live now: new-friends hangout", now, None)

    @contextlib.asynccontextmanager
    async def lifespan(_app):
        bootstrap()
        hub.start()
        yield
        await hub.stop()

    app = FastAPI(title="live-room-engagement-backend", docs_url=None, redoc_url=None, lifespan=lifespan)

    def room_or_404(room_id: str) -> dict:
        r = st.get_room(room_id)
        if not r:
            raise HTTPException(404, "unknown room")
        return r

    @app.get("/health")
    def health():
        return {"status": "ok", "store": st.backend}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/rooms")
    def rooms():
        return {"rooms": [{**r, "reactions": sum(st.kind_counts(r["id"]).values())} for r in st.list_rooms()],
                "store": st.backend, "limits": {"burst": limiter.capacity, "per_second": limiter.rate}}

    @app.post("/api/rooms/{room_id}/reactions")
    def react(room_id: str, body: ReactionIn, idempotency_key: str | None = Header(default=None)):
        room = room_or_404(room_id)
        event_id = idempotency_key or body.event_id
        if not event_id:
            raise HTTPException(422, "event_id or Idempotency-Key is required")
        prior = st.get_reaction(room_id, body.user_id, event_id)
        if prior:
            stats_counter["duplicate"] += 1
            return {"status": "duplicate", "reaction": prior}
        ok, retry = limiter.allow((room_id, body.user_id))
        if not ok:
            stats_counter["limited"] += 1
            return JSONResponse({"status": "rate_limited", "retry_after_s": round(retry, 2)}, 429,
                                headers={"Retry-After": str(max(1, int(retry + 0.999)))})
        offset = body.offset_ms if body.offset_ms is not None else int((time.time() - room["started_at"]) * 1000)
        row, created = st.add_reaction(room_id, body.user_id, event_id, body.kind, offset)
        if created:
            stats_counter["accepted"] += 1
            hub.publish(room_id, body.kind)
        else:
            stats_counter["duplicate"] += 1
        return {"status": "accepted" if created else "duplicate", "reaction": row}

    @app.websocket("/ws/rooms/{room_id}")
    async def ws_room(ws: WebSocket, room_id: str):
        if st.get_room(room_id) is None:
            await ws.close(code=4404)
            return
        await hub.join(room_id, ws)
        try:
            while True:
                await ws.receive_text()
        except WebSocketDisconnect:
            hub.leave(room_id, ws)

    @app.get("/api/rooms/{room_id}/replay")
    def replay(room_id: str):
        room = room_or_404(room_id)
        hist = st.histogram(room_id, BIN_S)
        return {"room": room, "bin_s": BIN_S, "bins": [{"t": b * BIN_S, "n": n} for b, n in hist],
                "kinds": st.kind_counts(room_id), "suggested": clips.suggest(hist, BIN_S),
                "clips": st.list_clips(room_id)}

    @app.post("/api/rooms/{room_id}/clips")
    def make_clip(room_id: str, body: ClipIn):
        room_or_404(room_id)
        if body.end_s <= body.start_s or body.end_s - body.start_s > 120:
            raise HTTPException(422, "a clip is 1 to 120 seconds long")
        return st.add_clip(room_id, body.user_id, body.start_s, body.end_s, body.label or "clip")

    @app.get("/api/ops")
    def ops():
        return stats_counter

    @app.get("/api/fanout")
    def fan(listeners: int = 5000, reactions_per_s: float = 40, window_ms: int = 250):
        if not (1 <= listeners <= 2_000_000 and 0 < reactions_per_s <= 100_000 and 50 <= window_ms <= 2000):
            raise HTTPException(422, "out of range")
        return fanout.simulate(listeners, reactions_per_s, window_ms=window_ms)

    @app.get("/api/experiment")
    def exp(scenario: Literal["lift", "aa", "srm"] = "lift"):
        if not st.has_cohort(scenario):
            st.load_cohort(scenario, experiment.cohort(scenario))
        return {**experiment.readout(st.cohort_counts(scenario)), "scenario": scenario,
                "description": experiment.SCENARIOS[scenario], "store": st.backend}

    @app.get("/api/eval")
    async def evaluate():
        if not eval_cache:
            eval_cache.update(await asyncio.to_thread(experiment.evaluate))
        return eval_cache

    @app.exception_handler(ValueError)
    async def bad(_req: Request, exc: ValueError):
        return JSONResponse({"detail": str(exc)}, 422)

    return app


app = build_app()
