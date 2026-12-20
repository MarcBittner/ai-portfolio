from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .pipeline import run
from .samples import CONFIGS, FIELD_NOTES, SAMPLES, SCOPING

app = FastAPI(title="Agency data onboarding workbench")
PAGE = (Path(__file__).parent / "page.html").read_text()


class RunIn(BaseModel):
    files: dict[str, str]
    configs: dict[str, dict]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


@app.get("/api/sample")
def sample():
    return {"files": SAMPLES, "configs": CONFIGS, "field_notes": FIELD_NOTES, "scoping": SCOPING}


@app.post("/api/run")
def run_it(body: RunIn):
    unknown = [k for k in body.files if k not in body.configs]
    if unknown:
        return {"error": f"no config for: {', '.join(unknown)}"}
    return run(body.files, body.configs)
