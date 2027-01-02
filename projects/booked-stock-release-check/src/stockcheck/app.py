"""The web service: one page, one run, one count. Nothing a visitor sends is kept."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import count, plan

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Will Saturday's release book the right stock?", docs_url=None, redoc_url=None, openapi_url=None)


class Run(BaseModel):
    choice: Literal["go", "out", "units"] = "go"


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/release")
def release():
    return plan.release_summary()


@app.post("/api/run")
def run(body: Run):
    return plan.run(body.choice)


@app.get("/api/count")
def counted():
    return count.for_page()


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
