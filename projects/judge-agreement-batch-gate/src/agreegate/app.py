from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse

from agreegate import agreement

STATIC = Path(__file__).with_name("static")
DEFAULT_LIMIT = 0.667

app = FastAPI(title="Judge agreement batch gate", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/check")
def check(
    limit: Annotated[float, Query(ge=0.4, le=0.9, allow_inf_nan=False)] = DEFAULT_LIMIT,
    sent: Annotated[int, Query(ge=0, le=agreement.MOST_SENT_BACK, multiple_of=agreement.STEP)] = 0,
) -> dict:
    return agreement.check(limit, sent)


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/app.js")
def script() -> FileResponse:
    return FileResponse(STATIC / "app.js", media_type="text/javascript")


@app.get("/style.css")
def style() -> FileResponse:
    return FileResponse(STATIC / "style.css", media_type="text/css")
