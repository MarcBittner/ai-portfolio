import io
import zipfile
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import gates, generators, pipeline

STATIC = Path(__file__).parent / "static"
MAX_UPLOAD = 4 * 1024 * 1024

app = FastAPI(title="Game Asset Forge")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

Prompt = Annotated[str, Query(min_length=1, max_length=120)]
Budget = Annotated[int, Query(ge=80, le=20000)]
Version = Annotated[str, Query(pattern="^[ab]$")]


class Track(BaseModel):
    heights: list[Annotated[float, Field(ge=0, le=10000)]] = Field(min_length=4, max_length=240)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/inspect")
def inspect(prompt: Prompt = "emerald crystal shard", budget: Budget = 1280, version: Version = "b"):
    return {"gates": pipeline.inspect(generators.Brief(prompt, budget, version))}


@app.get("/api/asset/{name}")
def asset(name: str, prompt: Prompt = "emerald crystal shard", budget: Budget = 1280, version: Version = "b"):
    if name not in pipeline.FILES:
        raise HTTPException(404, "unknown asset")
    files = pipeline.build(generators.Brief(prompt, budget, version))
    return Response(files[name], media_type=pipeline.FILES[name])


@app.get("/api/pack.zip")
def pack(prompt: Prompt = "emerald crystal shard", budget: Budget = 1280, version: Version = "b"):
    files = pipeline.build(generators.Brief(prompt, budget, version))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"content-disposition": 'attachment; filename="asset-pack.zip"'})


@app.post("/api/motion")
def motion(track: Track, version: Version = "b"):
    brief = generators.Brief("motion", 1280, version)
    keys = generators.motion(brief, track.heights)
    return {"keys": keys, "gates": gates.check_loop("uploaded clip", keys)}


@app.get("/api/stress")
def stress():
    return {v: pipeline.stress(v) for v in generators.VERSIONS}


@app.get("/api/feedback", response_class=PlainTextResponse)
def feedback(version: Version = "a"):
    return pipeline.feedback(version)


@app.post("/api/check")
async def check(request: Request, kind: Annotated[str, Query(pattern="^(glb|png|wav)$")],
                budget: Budget = 5000):
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "file is larger than 4 MB")
    try:
        if kind == "glb":
            return {"gates": gates.check_glb("upload", bytes(data), budget)}
        if kind == "png":
            return {"gates": gates.check_texture("upload", bytes(data))}
        return {"gates": gates.check_wav("upload", bytes(data), 2.0)}
    except Exception as exc:
        raise HTTPException(422, f"could not read that {kind} file: {str(exc)[:160]}") from exc
