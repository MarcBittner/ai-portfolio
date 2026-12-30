from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from modeldesk import engine, samples

app = FastAPI(title="Model Standards Desk", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"


class Review(BaseModel):
    name: str = Field(max_length=60)
    sql: str = Field(max_length=4000)
    spec: str = Field(max_length=4000)
    rules: list[str] = Field(default_factory=lambda: list(engine.DEFAULT_RULES), max_length=40)


class Rollout(BaseModel):
    rules: list[str] = Field(max_length=40)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta() -> dict:
    return {"models": samples.MODELS, "rules": engine.RULES}


@app.post("/api/review")
def review(body: Review) -> dict:
    try:
        return engine.review(body.name, body.sql, body.spec, body.rules)
    except engine.Refused as error:
        raise HTTPException(422, str(error)) from None


@app.post("/api/rollout")
def rollout(body: Rollout) -> dict:
    return {"models": engine.rollout(body.rules)}
