from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from cachewhy import __version__, core, reply, tickets

HERE = Path(__file__).parent
app = FastAPI(title="build-cache-miss-explainer", version=__version__)


class Build(BaseModel):
    dockerfile: str = Field(max_length=8000)
    dockerignore: str = Field(default="", max_length=2000)
    changed: list[str] = Field(default_factory=list, max_length=100)
    changed_args: list[str] = Field(default_factory=list, max_length=20)
    cold: bool = False


class Reply(Build):
    message: str = Field(default="", max_length=600)
    use_model: bool = False


def run(b: Build) -> dict:
    try:
        return core.analyze(b.dockerfile, b.dockerignore, core.Commit(b.changed, b.changed_args, b.cold))
    except core.BadInput as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "tickets": len(tickets.TICKETS)}


@app.get("/api/tickets")
def list_tickets() -> list[dict]:
    return tickets.TICKETS


@app.post("/api/analyze")
def analyze(body: Build) -> dict:
    return run(body)


@app.post("/api/reply")
def draft_reply(body: Reply, request: Request) -> dict:
    return reply.write(run(body), body.message, body.use_model, request.headers.get("x-visitor-id", ""))


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
