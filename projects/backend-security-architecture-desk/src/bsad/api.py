from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from bsad import __version__, brief, design, engine
from bsad.catalogue import BY_APP

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="backend-security-architecture-desk", version=__version__)


class DesignIn(BaseModel):
    facts: dict = Field(default_factory=dict)


class DesignBriefIn(BaseModel):
    facts: dict = Field(default_factory=dict)
    label: str = Field(default="Design", max_length=160)
    model: bool = True


class BriefIn(BaseModel):
    model: bool = True


class StatusIn(BaseModel):
    decisions: dict[str, dict] = Field(default_factory=dict)


def _app(app_id: str) -> dict:
    if app_id not in BY_APP:
        raise HTTPException(404, "unknown service")
    return BY_APP[app_id]


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/architecture")
def architecture():
    return engine.architecture()


@app.get("/api/portfolio")
def portfolio():
    return {"apps": engine.portfolio()}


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


@app.post("/api/register/{app_id}/brief")
def register_brief(app_id: str, body: BriefIn, x_visitor_id: str = Header(default="")):
    a = _app(app_id)
    return brief.register_note(a, engine.register(app_id), body.model, x_visitor_id)


@app.post("/api/status")
def status(body: StatusIn):
    return engine.status_update(body.decisions)


@app.get("/api/design/samples")
def design_samples():
    return {"samples": design.SAMPLES}


@app.post("/api/design")
def review_design(body: DesignIn):
    return design.review(body.facts)


@app.post("/api/design/brief")
def design_brief(body: DesignBriefIn, x_visitor_id: str = Header(default="")):
    reviewed = design.review(body.facts)
    return brief.design_note(body.label, reviewed, body.model, x_visitor_id)
