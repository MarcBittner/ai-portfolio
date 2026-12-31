from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import model, sim

MAX_BODY = 10_000
app = FastAPI(title="Accelerator tradeoff bench", docs_url=None, redoc_url=None)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Chip(Strict):
    tflops: float = Field(ge=10, le=100_000)
    mem_gbs: float = Field(ge=10, le=100_000)
    mem_gb: float = Field(ge=1, le=10_000)
    link_gbs: float = Field(ge=1, le=20_000)
    link_us: float = Field(ge=0.05, le=100)
    watts: float = Field(ge=10, le=5_000)
    usd: float = Field(ge=100, le=1_000_000)


class Design(Strict):
    chip: Chip
    chips: int = Field(ge=1, le=1024)


class Ask(Strict):
    net: Literal["dense70", "moe700", "moe2t", "moe16t"] = "moe700"
    context: int = Field(32_000, ge=128, le=2_000_000)
    output: int = Field(800, ge=16, le=8_000)
    batch: int = Field(64, ge=1, le=1024)
    weight_bytes: Literal[0.5, 1, 2] = 1
    attention: Literal["full", "window", "linear"] = "full"
    draft: int = Field(0, ge=0, le=8)
    accept: float = Field(0.6, ge=0, le=1)
    a: Design
    b: Design


class Traffic(Ask):
    rate: float = Field(2.0, ge=0.05, le=1000)


def parts(ask: Ask, design: Design):
    load = model.Load(**ask.model_dump(include={"context", "output", "batch", "weight_bytes", "attention",
                                                "draft", "accept"}))
    return model.NETS[ask.net], model.Chip(**design.chip.model_dump()), design.chips, load


@app.middleware("http")
async def limits(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY):
        return JSONResponse({"detail": "That is too long for this page."}, 413)
    answer = await call_next(request)
    answer.headers["cache-control"] = "private, no-store"
    return answer


@app.exception_handler(RequestValidationError)
async def invalid(request, error):
    first = error.errors()[0]
    name = ".".join(str(p) for p in first["loc"][1:]) or "request"
    return JSONResponse({"detail": f"{name}: {first['msg']}"}, 422)


@app.exception_handler(ValueError)
async def refused(request, error):
    return JSONResponse({"detail": str(error)}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/presets")
def presets():
    return {"nets": {k: v.name for k, v in model.NETS.items()}, "chips": model.CHIPS}


@app.post("/api/estimate")
def estimate(ask: Ask):
    a, b = parts(ask, ask.a), parts(ask, ask.b)
    return {"a": model.estimate(*a), "b": model.estimate(*b), "spend": model.spend(*a),
            "techniques": model.techniques(*a),
            "workloads": [{"name": net.name, "a": model.estimate(net, *a[1:]), "b": model.estimate(net, *b[1:])}
                          for net in model.NETS.values()]}


@app.post("/api/traffic")
def traffic(ask: Traffic):
    args = parts(ask, ask.a)
    return {name: sim.run(*args, ask.rate, continuous=flag) for name, flag in
            (("continuous", True), ("static", False))}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
