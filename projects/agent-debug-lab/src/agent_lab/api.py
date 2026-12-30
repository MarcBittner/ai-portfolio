from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .agent import config, evaluate
from .data import LABS, SETTINGS

app = FastAPI(title="Agent debugging lab")
PAGE = Path(__file__).parent / "static" / "index.html"


class Run(BaseModel):
    lab: str
    settings: dict[str, str] = {}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return PAGE.read_text()


@app.get("/api/labs")
def labs() -> dict:
    return {
        "labs": [{"id": k, "title": v["title"], "brief": v["brief"], "hints": v["hints"],
                  "start": config(k)} for k, v in LABS.items()],
        "settings": {k: {"label": v[0], "options": v[1]} for k, v in SETTINGS.items()},
    }


@app.post("/api/run")
def run_lab(body: Run) -> dict:
    if body.lab not in LABS:
        raise HTTPException(404, "field lab: unknown lab")
    for name, value in body.settings.items():
        if name not in SETTINGS or value not in SETTINGS[name][1]:
            raise HTTPException(422, f"field settings.{name}: unknown value")
    return evaluate(config(body.lab, body.settings))
