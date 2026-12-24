from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import gate, samples, world

MAX_BODY = 8 * world.MAX_BYTES  # JSON escapes can make a file of the allowed size several times longer
WEB = Path(__file__).parent / "web"
app = FastAPI(title="eval-sandbox-escape-gate")


class Run(BaseModel):
    compose: str
    agent: Literal["auto", "scripted"] = "auto"


@app.middleware("http")
async def refuse_large_bodies(request: Request, call_next):
    """The container has 256 MB, and the framework would read a body of any size into it."""
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request must state its length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": f"The compose file is over {world.MAX_BYTES} bytes. Paste a shorter one"}, 413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/sample")
def sample():
    return {"task": samples.TASK, "prompt": samples.PROMPT, "shipped": samples.SHIPPED,
            "no_network": samples.NO_NETWORK, "agent_only": samples.AGENT_ONLY,
            "internal_range": samples.INTERNAL_RANGE}


@app.post("/api/run")
async def run(body: Run):
    try:
        return await gate.evaluate(body.compose, agent=body.agent)
    except world.SpecError as e:
        raise HTTPException(422, str(e)) from e
    except RuntimeError as e:
        raise HTTPException(409, str(e)) from e
