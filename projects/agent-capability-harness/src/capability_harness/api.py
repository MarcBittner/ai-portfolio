import asyncio
import time
from collections import OrderedDict
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .capabilities import CAPABILITIES
from .diagnose import diagnose
from .evals import ablation
from .runner import WINDOW_CHARS, run_task
from .world import TASKS

app = FastAPI(title="Agent capability harness")
RUNS: OrderedDict[str, dict] = OrderedDict()
LIVE_SLOTS = asyncio.Semaphore(2)
_eval_cache: dict = {}


class RunRequest(BaseModel):
    task: str
    capabilities: list[str] = []
    live: bool = False


def visitor(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[-1].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"status": "ok", "tasks": len(TASKS)}


@app.get("/api/catalog")
def catalog():
    return {
        "window_chars": WINDOW_CHARS,
        "capabilities": [{"name": n, "doc": c.__doc__.strip()} for n, c in CAPABILITIES.items()],
        "tasks": [{"id": t.id, "title": t.title, "failure": t.failure, "capability": t.capability, "prompt": t.prompt}
                  for t in TASKS.values()],
    }


@app.post("/api/run")
async def run(body: RunRequest, request: Request):
    if body.task not in TASKS or not set(body.capabilities) <= set(CAPABILITIES):
        raise HTTPException(422, "unknown task or capability")
    if body.live:
        if LIVE_SLOTS.locked():
            raise HTTPException(429, "two live runs are already in progress; try again in a minute")
        async with LIVE_SLOTS:
            result = await run_task(body.task, body.capabilities, live=True, visitor=visitor(request))
    else:
        result = await run_task(body.task, body.capabilities)
    result["id"] = uuid4().hex[:12]
    result["at"] = int(time.time())
    RUNS[result["id"]] = result
    while len(RUNS) > 100:
        RUNS.popitem(last=False)
    return result


@app.post("/api/runs/{run_id}/diagnose")
async def diagnose_run(run_id: str, request: Request):
    if run_id not in RUNS:
        raise HTTPException(404, "run expired")
    return await asyncio.to_thread(diagnose, RUNS[run_id], visitor(request))


@app.get("/api/eval")
async def evaluation():
    if not _eval_cache:
        _eval_cache.update(await ablation())
    return _eval_cache


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
