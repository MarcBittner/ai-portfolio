from pathlib import Path

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError

from . import detect, redteam
from .catalogue import CONTROLS
from .engine import Exception_, System, ai_act_note, assess, gate, standard

HERE = Path(__file__).parent
SYSTEMS = HERE.parents[1] / "systems"
app = FastAPI(title="AI system security review desk")


class Manifest(BaseModel):
    manifest: str = Field(max_length=20_000)
    exceptions: list[Exception_] = []


def parse(text: str) -> System:
    try:
        return System.model_validate(yaml.safe_load(text))
    except (yaml.YAMLError, ValidationError) as e:
        raise HTTPException(422, f"manifest not accepted: {str(e)[:400]}") from e


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/systems")
def systems():
    return [{"id": p.stem, "name": yaml.safe_load(p.read_text())["name"], "manifest": p.read_text()}
            for p in sorted(SYSTEMS.glob("*.yaml"))]


@app.get("/api/controls")
def controls():
    return CONTROLS


@app.post("/api/review")
def review(m: Manifest):
    s = parse(m.manifest)
    return {"register": assess(s), "gate": gate(s, m.exceptions), "redteam": redteam.run(s),
            "standard": standard(s), "ai_act": ai_act_note(s)}


@app.get("/api/detections")
def detections():
    return {"events": detect.SAMPLE, "alerts": detect.alerts(detect.SAMPLE)}
