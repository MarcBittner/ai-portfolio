"""One page and two calls. The server keeps nothing: the visitor's rules travel with each request."""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import count, releases

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Three team release check", docs_url=None, redoc_url=None, openapi_url=None)


class ClientRule(BaseModel):
    may_break: int | None = Field(None, ge=0, le=100)
    never: str | None = Field(None, max_length=60)


class Rules(BaseModel):
    rules: dict[str, ClientRule] = Field(default_factory=dict, max_length=len(releases.CLIENTS))


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/start")
def start():
    return {"releases": [{"client": key, "team": c["team"], "who": c["client"],
                          "cases": len(releases.cases_of(key))} for key, c in releases.CLIENTS.items()]}


@app.post("/api/check")
def check(body: Rules):
    chosen = {}
    for client, own in body.rules.items():
        if client not in releases.CLIENTS:
            raise HTTPException(422, "There is no such team.")
        if own.never and own.never not in releases.kinds_of(client):
            raise HTTPException(422, "That client has no cases of this kind.")
        chosen[client] = own.model_dump(exclude_none=True)
    return releases.check(chosen) | {"count": count.count()}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
