"""FastAPI app: edit the steering file, replay the tasks, try one on a real model."""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, core, evaluate, gateway, live
from .tasks import BY_ID, TASKS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="steering-file-replay-gate", version=__version__)


class GateIn(BaseModel):
    file: str = Field(max_length=8000)
    model: str = Field(default="current", pattern="^(current|candidate)$")


class LiveIn(BaseModel):
    file: str = Field(max_length=8000)
    task_id: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "tasks": len(TASKS)}


@app.get("/api/config")
def config() -> dict:
    return {"base": core.BASE_FILE, "scenarios": core.SCENARIOS,
            "models": {k: v["label"] for k, v in core.MODELS.items()},
            "tasks": [{"id": t["id"], "stage": t["stage"], "ask": t["ask"]} for t in TASKS],
            "llm_gateway": gateway.configured()}


@app.post("/api/gate")
def gate(body: GateIn) -> dict:
    return core.gate(body.file, body.model)


@app.post("/api/live")
def try_live(body: LiveIn, req: Request) -> dict:
    task = BY_ID.get(body.task_id)
    if not task:
        raise HTTPException(404, "unknown task")
    visitor = (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()
    try:
        text, tier, label = gateway.chat(live.SYSTEM, live.prompt(body.file, task), visitor, max_tokens=200)
    except gateway.GatewayError as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True, "tier": tier, "label": label, "raw": text[:1500], **live.judge(text, task)}


@app.get("/api/eval")
def eval_() -> dict:
    return evaluate.run()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
