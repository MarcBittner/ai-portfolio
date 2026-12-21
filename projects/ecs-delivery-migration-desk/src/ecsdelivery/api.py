from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, llm, migration, pipeline, stack

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="ecs-delivery-migration-desk", docs_url=None, redoc_url=None)


class NarrateIn(BaseModel):
    kind: str = Field(pattern="^(stack|pipeline|migration)$")
    id: str = Field(max_length=80)
    sid: str = Field(default="anon", max_length=64)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL")), "modules": len(stack.MODULES), "stacks": len(stack.ENVS)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/catalog")
def catalog():
    return {
        "stacks": [{"id": e, "title": f"{e} stack", "approval": stack.ENVS[e]["approval"]} for e in stack.ENV_ORDER],
        "plans": [{"id": k, "title": v["title"], "env": v["env"], "guided": v.get("guided", False)} for k, v in stack.PLANS.items()],
        "workflows": [{"id": k, "title": v["title"], "guided": k in pipeline.GUIDED} for k, v in pipeline.WORKFLOWS.items()],
        "migrations": [{"id": k, "title": v["title"], "guided": v.get("guided", False)} for k, v in migration.DEPLOYS.items()],
    }


@app.get("/api/stack/{env}")
def get_stack(env: str):
    if env not in stack.ENVS:
        raise HTTPException(404, "unknown environment")
    return stack.render(env)


@app.get("/api/plan/{plan_id}")
def get_plan(plan_id: str):
    if plan_id not in stack.PLANS:
        raise HTTPException(404, "unknown plan")
    return stack.review(plan_id)


@app.get("/api/pipeline/{name}")
def get_pipeline(name: str):
    if name not in pipeline.WORKFLOWS:
        raise HTTPException(404, "unknown workflow")
    return pipeline.audit(name)


@app.get("/api/pipeline-generated/{service}")
def get_generated(service: str):
    return pipeline.generate(service)


@app.get("/api/migration/{name}")
def get_migration(name: str):
    if name not in migration.DEPLOYS:
        raise HTTPException(404, "unknown migration scenario")
    return migration.run(name)


@app.get("/api/taskdef/{legacy}")
def get_taskdef(legacy: str):
    if legacy not in migration.LEGACY:
        raise HTTPException(404, "unknown legacy service")
    return migration.task_definition(legacy)


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluate.run()


@app.get("/api/eval")
def eval_report():
    return _eval()


@app.post("/api/narrate")
def narrate(body: NarrateIn, request: Request):
    if body.kind == "stack":
        if body.id not in stack.PLANS:
            raise HTTPException(404, "unknown plan")
        facts, template = llm.stack_facts(stack.review(body.id))
    elif body.kind == "pipeline":
        if body.id not in pipeline.WORKFLOWS:
            raise HTTPException(404, "unknown workflow")
        facts, template = llm.pipeline_facts(pipeline.audit(body.id))
    else:
        if body.id not in migration.DEPLOYS:
            raise HTTPException(404, "unknown migration scenario")
        facts, template = llm.migration_facts(migration.run(body.id))
    visitor = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    note = llm.narrate(facts, template, visitor)
    return {"text": note.text, "tier": note.tier, "label": note.label, "grounded": note.grounded}
