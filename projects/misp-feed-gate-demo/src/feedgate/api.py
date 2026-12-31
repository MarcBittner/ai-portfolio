from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import core, data

STATIC = Path(__file__).parent / "static"
MAX_BODY = 300_000
app = FastAPI(title="MISP feed gate", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            return JSONResponse({"detail": "event: too large (300 KB at most)"}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


class Ask(BaseModel):
    event: str
    as_of: date
    overrides: dict[str, str] = Field(default_factory=dict)


def screened(body: Ask) -> dict:
    try:
        return core.screen(body.event, body.as_of, body.overrides)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {"event": data.SAMPLE_JSON, "as_of": data.AS_OF}


@app.post("/api/screen")
def screen(body: Ask):
    result = screened(body)
    return {**result, "files": core.files(result), "replay": core.replay(result)}


@app.post("/api/bundle")
def bundle(body: Ask):
    return Response(core.bundle(screened(body)), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="detection-bundle.zip"'})
