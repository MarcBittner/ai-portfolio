import contextlib
import dataclasses
import pathlib
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .cases import CASES, bad_step, correct_plan, judge
from .models import LiveModelError, live, scripted
from .release import AuditLog, release
from .runtime import run_agent
from .spec import AGENTS, DEPLOYED, MODELS, PROPOSED, AgentSpec
from .tools import REGISTRY, build_server

STATIC = pathlib.Path(__file__).parent / "static"


class RunRequest(BaseModel):
    spec: AgentSpec
    case: str
    model_source: Literal["scripted", "live"] = "scripted"
    wrong_turn: bool = Field(False, description="scripted only: show a run where the model takes the wrong turn")


def create_app() -> FastAPI:
    server = build_server()
    mcp_app = server.streamable_http_app()
    audit = AuditLog()

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI):
        async with server.session_manager.run():
            yield

    app = FastAPI(title="Agent release desk", version="0.1.0", lifespan=lifespan)

    def known(spec: AgentSpec) -> None:
        if spec.agent not in AGENTS:
            raise HTTPException(422, "unknown agent")
        if spec.model not in MODELS:
            raise HTTPException(422, "unknown model")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/catalog")
    def catalog() -> dict:
        return {
            "agents": [
                {
                    "id": key,
                    "title": title,
                    "deployed": DEPLOYED[key].model_dump(),
                    "proposed": PROPOSED[key].model_dump(),
                    "cases": [{"id": c.id, "title": c.title, "task": c.task} for c in CASES[key]],
                }
                for key, title in AGENTS.items()
            ],
            "models": {k: dataclasses.asdict(m) for k, m in MODELS.items()},
            "tools": {k: dataclasses.asdict(t) for k, t in REGISTRY.items()},
        }

    @app.post("/api/release")
    async def post_release(spec: AgentSpec) -> dict:
        known(spec)
        report = await release(spec, server, audit)
        del audit.entries[:-200]
        return report

    @app.post("/api/run")
    async def post_run(req: RunRequest) -> dict:
        known(req.spec)
        case = next((c for c in CASES[req.spec.agent] if c.id == req.case), None)
        if case is None:
            raise HTTPException(422, "unknown case")
        info: dict = {}
        if req.model_source == "live":
            help_lines = "\n".join(
                f"- {t.name}({', '.join(t.inputSchema.get('properties', {}))}): {REGISTRY[t.name].summary}"
                for t in await server.list_tools()
                if t.name in req.spec.tools
            )
            try:
                planner = live(case.task, help_lines, info)
                run = await run_agent(req.spec, server, planner, case.task)
            except LiveModelError as e:
                raise HTTPException(502, f"Live model run failed: {e}. The scripted run still works.") from e
        else:
            model = dataclasses.replace(MODELS[req.spec.model], slip_rate=1.0 if req.wrong_turn else 0.0)
            planner = scripted(model, correct_plan(case, req.spec.tools), bad_step(case), case.id)
            run = await run_agent(req.spec, server, planner, case.task)
        return {
            **run,
            "passed": judge(case, req.spec.tools, run),
            "task": case.task,
            "model": info.get("label") or "scripted stand-in, not a language model",
        }

    @app.get("/api/audit")
    def get_audit() -> dict:
        return {"intact": audit.verify(), "entries": audit.entries[-20:][::-1]}

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    app.mount("/mcp", mcp_app)
    return app


app = create_app()
