from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import rates
from .memory import MemoryStore
from .payouts import FlakyGateway, PayoutService
from .report import STAGES, run_stage
from .store import EVENTS, PARTNERS, SqliteStore

STATIC = Path(__file__).parent / "static"


class PayoutIn(BaseModel):
    cents: int = Field(gt=0, le=10_000_000)
    fail_first: int = Field(0, ge=0, le=10)


def create_app() -> FastAPI:
    app = FastAPI(title="slow-endpoint-triage")
    store = SqliteStore()
    state = {"service": PayoutService(FlakyGateway(), sleep=lambda _s: None)}

    @app.get("/health")
    def health() -> dict:
        return {"ok": True, "partners": PARTNERS, "events": EVENTS}

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/api/report/{stage}")
    def report(stage: str) -> dict:
        if stage not in STAGES:
            raise HTTPException(404, f"stage must be one of {list(STAGES)}")
        with store.lock:
            run = run_stage(store, stage)
        top = sorted(run.rows, key=lambda r: -r[3])[:5]
        return {
            "stage": run.stage,
            "description": run.description,
            "ms": run.ms,
            "queries": run.queries,
            "index": store.has_index(),
            "partners": len(run.rows),
            "grand_total_cents": sum(r[3] for r in run.rows),
            "top": [{"id": r[0], "name": r[1], "events": r[2], "cents": r[3]} for r in top],
        }

    @app.get("/api/rates/{mode}")
    def rate_lookup(mode: str) -> dict:
        if mode not in ("scan", "bisect"):
            raise HTTPException(404, "mode must be scan or bisect")
        with store.lock:
            r, ev = store.rates(), store.all_events()
        out = rates.run_lookup(mode, r, ev)
        return {"mode": out.mode, "ms": out.ms, "comparisons": out.comparisons, "commission_cents": out.commission_cents, "events": len(ev)}

    @app.post("/api/payouts")
    def payout(body: PayoutIn, idempotency_key: str = Header(min_length=4, max_length=64)) -> dict:
        o = state["service"].submit(idempotency_key, body.cents, body.fail_first)
        svc = state["service"]
        return {
            "key": o.key, "status": o.status, "attempts": o.attempts, "replayed": o.replayed, "log": o.log,
            "gateway_sends": len(svc.gateway.sent), "ledger_rows": len(svc.ledger), "dead_letter": list(svc.dead_letter),
        }

    @app.post("/api/payouts/reset")
    def reset() -> dict:
        state["service"] = PayoutService(FlakyGateway(), sleep=lambda _s: None)
        return {"ok": True}

    @app.get("/api/architecture")
    def architecture() -> dict:
        with store.lock:
            mem = MemoryStore(store.partners(), store.all_events())
            sql_rows = run_stage(store, "single").rows
            mem_rows = run_stage(mem, "single").rows
            mem_naive = run_stage(mem, "naive").rows
        return {
            "layers": [
                {"name": "api.py", "role": "HTTP in and out only"},
                {"name": "report.py, rates.py, payouts.py", "role": "business rules, depend on the PartnerStore port, not on SQL"},
                {"name": "store.py (SQLite) and memory.py (lists)", "role": "two adapters for the same port"},
            ],
            "same_totals_across_adapters": sql_rows == mem_rows == mem_naive,
            "rows_compared": len(sql_rows),
        }

    return app


app = create_app()
