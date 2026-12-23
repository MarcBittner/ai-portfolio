from datetime import date
from importlib.resources import files

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from . import pipeline

app = FastAPI(title="school-data-incident-sizing")


def jsonable(value):
    if isinstance(value, dict):
        return {k: jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [jsonable(v) for v in value]
    return value.isoformat() if isinstance(value, date) else value


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/incidents")
def incidents():
    return [{"key": k, "label": v["label"]} for k, v in pipeline.INCIDENTS.items()]


@app.get("/api/load")
def load(incident: str = "new_code", fixed: bool = False):
    if incident not in pipeline.INCIDENTS:
        raise HTTPException(404, "unknown incident")
    return jsonable(pipeline.run(incident, fixed))


@app.get("/", response_class=HTMLResponse)
def index():
    return files("schooldata").joinpath("static", "index.html").read_text()
