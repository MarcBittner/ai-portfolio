from __future__ import annotations

import asyncio
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import infra, sim
from .live import MODEL_LABEL, Service

STATIC_DIR = Path(__file__).parent / "static"


class JobIn(BaseModel):
    tenant: str = Field(default="demo", min_length=1, max_length=32, pattern=r"^[a-z0-9-]+$")
    prompt: str = Field(min_length=1, max_length=500)


class SimIn(BaseModel):
    jobs: int = Field(default=500, ge=1, le=3000)
    workers: int = Field(default=8, ge=1, le=64)
    visibility_timeout: float = Field(default=30.0, ge=0.5, le=600)
    max_receives: int = Field(default=3, ge=1, le=10)
    mean_seconds: float = Field(default=3.0, ge=0.1, le=30)
    failure_rate: float = Field(default=0.05, ge=0, le=0.9)
    poison_rate: float = Field(default=0.01, ge=0, le=0.5)
    seed: int = Field(default=7, ge=0, le=10**6)


class InfraIn(BaseModel):
    api_tasks: int = Field(default=3, ge=1, le=50)
    worker_tasks: int = Field(default=8, ge=1, le=200)
    task_vcpu: float = Field(default=0.5, ge=0.25, le=4)
    task_gb: float = Field(default=1.0, ge=0.5, le=16)
    db_class: str = Field(default="db.t4g.medium", pattern=r"^db\.(t4g\.medium|r6g\.large)$")
    multi_az: bool = True
    azs: int = Field(default=2, ge=2, le=3)
    sloppy: bool = False


def create_app(service: Service | None = None, start_worker: bool = True) -> FastAPI:
    svc = service or Service()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        task = asyncio.create_task(svc.run_forever()) if start_worker else None
        yield
        if task:
            task.cancel()

    app = FastAPI(title="llm-task-queue-aws", lifespan=lifespan)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/v1/jobs", status_code=202)
    def submit(body: JobIn, idempotency_key: Annotated[str | None, Header(max_length=64)] = None):
        job, created, wait = svc.submit(body.tenant, body.prompt, idempotency_key, time.monotonic())
        if wait:
            return JSONResponse({"detail": "rate limit: 5 burst, 1 per second per tenant"}, status_code=429, headers={"Retry-After": str(int(wait) + 1)})
        return JSONResponse({**job, "replayed": not created}, status_code=202 if created else 200)

    @app.get("/v1/jobs/{job_id}")
    def get_job(job_id: str):
        job = svc.jobs.get(job_id)
        if not job:
            raise HTTPException(404, "unknown job")
        return job

    @app.get("/v1/queue")
    def queue_state() -> dict:
        return {"depth": svc.queue.depth(time.monotonic()), "visibility_timeout": svc.queue.visibility_timeout, "max_receives": svc.queue.max_receives, "model": MODEL_LABEL}

    @app.post("/v1/simulate")
    def simulate(body: SimIn) -> dict:
        return sim.run(sim.SimParams(**body.model_dump()))

    @app.post("/v1/tune")
    def tune(body: SimIn) -> dict:
        return {"rows": sim.tune(sim.SimParams(**body.model_dump()))}

    @app.post("/v1/infra")
    def plan(body: InfraIn) -> dict:
        p = infra.InfraParams(**body.model_dump())
        files = infra.render(p)
        checks = infra.lint(files)
        return {"files": files, "lint": checks, "lint_failed": sum(1 for c in checks if not c["pass"]), "cost": infra.cost(p)}

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app


app = create_app()

