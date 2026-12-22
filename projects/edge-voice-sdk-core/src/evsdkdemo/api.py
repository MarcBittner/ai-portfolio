import json
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import binding, clips, offline, release

app = FastAPI(title="Offline voice SDK core", version=binding.version())
DIST = Path(os.environ.get("EVSDK_DIST", Path(__file__).resolve().parents[2] / "dist"))


class Stream(BaseModel):
    clip: str = Field(pattern="^(" + "|".join(clips.CLIPS) + ")$")
    chunk_ms: int = Field(20, ge=1, le=1000)
    hangover_ms: int = Field(300, ge=20, le=2000)
    threshold_db: float = Field(-35, ge=-90, le=0)


@app.get("/health")
def health():
    return {"status": "ok", "sdk": binding.version()}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/clips")
def clip_list():
    return [{"id": k, "title": v[0]} for k, v in clips.CLIPS.items()]


@app.post("/api/stream")
def stream(req: Stream):
    pcm = clips.samples(req.clip)
    step = clips.RATE * req.chunk_ms // 1000
    with binding.Session(clips.RATE, req.hangover_ms, req.threshold_db) as session:
        early = session.feed(pcm[:step])
        session.start()
        calls = 0
        for at in range(0, len(pcm), step):
            session.feed(pcm[at:at + step])
            calls += 1
        session.stop()
        return {"events": session.events, "health": session.health(), "feed_calls": calls,
                "feed_before_start": early, "duration_ms": len(pcm) * 1000 // clips.RATE,
                "envelope": clips.envelope(pcm)}


@app.get("/api/release-check")
def release_check(variant: str = "current"):
    return release.check("broken" if variant == "broken" else "current")


@app.get("/api/offline")
def offline_cases():
    return {"license": offline.LICENSE_CASES, "pack": offline.PACK_CASES, "device": offline.DEVICE,
            "installed_pack": offline.INSTALLED_PACK}


@app.post("/api/license/{case}")
def license_check(case: str):
    return offline.check_license(case if case in offline.LICENSE_CASES else "valid")


@app.post("/api/pack/{case}")
def pack_check(case: str):
    return offline.check_pack(case if case in offline.PACK_CASES else "valid")


@app.get("/api/packages")
def packages():
    manifest = DIST / "manifest.json"
    return json.loads(manifest.read_text()) if manifest.exists() else []


@app.get("/api/backend")
def backend(device: str = "CPU", model: str = "CPU"):
    known = set(binding.BACKENDS.values())
    dev = [d for d in device.split(",") if d in known]
    mod = [m for m in model.split(",") if m in known]
    return {"backend": binding.select_backend(dev, mod)}
