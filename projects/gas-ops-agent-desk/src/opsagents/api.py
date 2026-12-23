from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .agent import Config, run
from .evals import CASES, evaluate
from .fleet import Fleet
from .tools import TOOLS

app = FastAPI(title="gas-ops-agent-desk")
fleet = Fleet()
STATIC = Path(__file__).parent / "static"


class Ask(BaseModel):
    config: Config
    question: str = Field(min_length=1, max_length=300)


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:60]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/setup")
def setup():
    return {"tools": TOOLS, "config": Config().model_dump(), "cases": CASES}


@app.post("/api/ask")
def ask(body: Ask, request: Request):
    return run(body.config, body.question, visitor(request))


@app.post("/api/evaluate")
def cases(config: Config, request: Request):
    # Cases always run on the repeatable planner, so a release is judged the same way every time.
    return evaluate(config.model_copy(update={"planner": "rules"}), visitor(request))


@app.post("/api/deploy")
def deploy(config: Config):
    results = evaluate(config.model_copy(update={"planner": "rules"}))
    failed = [r["id"] for r in results if not r["passed"]]
    if failed:
        raise HTTPException(409, f"Not deployed: {len(failed)} of {len(results)} cases fail")
    writes = any(TOOLS[t]["writes"] for t in config.tools if t in TOOLS)
    version = fleet.deploy("triage", writes, f"{len(results)} of {len(results)} cases pass, "
                                             f"tools {', '.join(sorted(config.tools))}")
    return {"version": version}


@app.get("/api/fleet")
def get_fleet():
    return {"agents": fleet.agents(), "audit": fleet.audit()}


@app.post("/api/fleet/{agent_id}/narrow")
def narrow(agent_id: str):
    if not fleet.narrow(agent_id):
        raise HTTPException(409, "That agent is already read only, or does not exist")
    return get_fleet()


@app.post("/api/reset")
def reset():
    fleet.reset()
    return get_fleet()
