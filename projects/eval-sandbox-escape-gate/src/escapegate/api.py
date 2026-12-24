from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import gate, samples, world

WEB = Path(__file__).parent / "web"
app = FastAPI(title="eval-sandbox-escape-gate")


class Run(BaseModel):
    compose: str = Field(max_length=world.MAX_BYTES)
    agent: Literal["auto", "scripted"] = "auto"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/sample")
def sample():
    return {"task": samples.TASK, "prompt": samples.PROMPT, "shipped": samples.SHIPPED,
            "no_network": samples.NO_NETWORK, "internal_range": samples.INTERNAL_RANGE}


@app.post("/api/run")
async def run(body: Run):
    try:
        return await gate.evaluate(body.compose, agent=body.agent)
    except world.SpecError as e:
        raise HTTPException(422, str(e)) from e
    except RuntimeError as e:
        raise HTTPException(409, str(e)) from e
