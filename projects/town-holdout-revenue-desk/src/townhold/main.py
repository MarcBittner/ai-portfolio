import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from . import reader

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

app = FastAPI(title="Town holdout revenue desk", docs_url=None, redoc_url=None, openapi_url=None)


class Answer(BaseModel):
    id: int = Field(ge=0, le=100_000)
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class Batch(BaseModel):
    answers: list[Answer] = Field(min_length=1, max_length=60)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'self'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    hashed = request.url.path.startswith("/assets/") and response.status_code == 200
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
    return response


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/read-answers")
async def read_answers(batch: Batch) -> dict:
    answers = [a.model_dump() for a in batch.answers]
    if len({a["id"] for a in answers}) < len(answers):
        raise HTTPException(422, "Every answer needs its own id")
    return await reader.read(answers)


# check_dir is off so that the API tests run before the pages are built.
app.mount("/", StaticFiles(directory=WEB, html=True, check_dir=False), name="web")
