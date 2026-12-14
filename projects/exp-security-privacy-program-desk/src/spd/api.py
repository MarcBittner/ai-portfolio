from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from spd import __version__, engine, redact, vendor
from spd.catalogue import BY_APP

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="exp-security-privacy-program-desk", version=__version__)


class StatusIn(BaseModel):
    decisions: dict[str, dict] = Field(default_factory=dict)


class VendorIn(BaseModel):
    doc: str = Field(min_length=20, max_length=8000)
    data: str = "regulated"


class RedactIn(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


def _app(app_id: str) -> dict:
    if app_id not in BY_APP:
        raise HTTPException(404, "unknown system")
    return BY_APP[app_id]


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/portfolio")
def portfolio():
    return {"apps": engine.portfolio(), "vendors": vendor.VENDORS, "redact_sample": redact.SAMPLE}


@app.get("/api/register/{app_id}")
def register(app_id: str):
    a = _app(app_id)
    return {"app": engine.app_summary(a), "rows": engine.register(app_id)}


@app.get("/api/register-csv/{app_id}", response_class=PlainTextResponse)
def register_csv(app_id: str):
    _app(app_id)
    return PlainTextResponse(engine.register_csv(app_id), media_type="text/csv")


@app.get("/api/pia/{app_id}", response_class=PlainTextResponse)
def pia(app_id: str):
    _app(app_id)
    return PlainTextResponse(engine.pia_doc(app_id), media_type="text/markdown")


@app.post("/api/vendor-review")
def vendor_review(body: VendorIn):
    if body.data not in ("internal", "confidential", "regulated"):
        raise HTTPException(422, "data must be internal, confidential or regulated")
    return vendor.review(body.doc, body.data)


@app.post("/api/redact")
def redact_text(body: RedactIn):
    return redact.redact(body.text)


@app.post("/api/status")
def status(body: StatusIn):
    return engine.status_update(body.decisions)
