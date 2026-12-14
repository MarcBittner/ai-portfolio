from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from sead import __version__, engine, pipeline
from sead.catalogue import BY_APP

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="security-architecture-engagement-desk", version=__version__)


class WorkflowIn(BaseModel):
    text: str = Field(min_length=10, max_length=20000)


class StatusIn(BaseModel):
    decisions: dict[str, dict] = Field(default_factory=dict)


def _app(app_id: str) -> dict:
    if app_id not in BY_APP:
        raise HTTPException(404, "unknown application")
    return BY_APP[app_id]


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/portfolio")
def portfolio():
    return {"apps": engine.portfolio(), "samples": {"bad": pipeline.SAMPLE_BAD, "good": pipeline.SAMPLE_GOOD}}


@app.get("/api/register/{app_id}")
def register(app_id: str):
    a = _app(app_id)
    return {"app": engine.app_summary(a), "rows": engine.register(app_id)}


@app.get("/api/register-csv/{app_id}", response_class=PlainTextResponse)
def register_csv(app_id: str):
    _app(app_id)
    return PlainTextResponse(engine.register_csv(app_id), media_type="text/csv")


@app.get("/api/pattern/{app_id}", response_class=PlainTextResponse)
def pattern(app_id: str):
    _app(app_id)
    return PlainTextResponse(engine.pattern_doc(app_id), media_type="text/markdown")


@app.get("/api/pentest/{app_id}")
def pentest(app_id: str):
    _app(app_id)
    return engine.pentest_scope(app_id)


@app.post("/api/pipeline")
def pipeline_scan(body: WorkflowIn):
    return pipeline.scan(body.text)


@app.post("/api/status")
def status(body: StatusIn):
    return engine.status_update(body.decisions)
