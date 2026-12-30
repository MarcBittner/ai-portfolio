"""The server keeps nothing: the page sends its list of actions and gets the state they lead to."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from rundesk.pipeline import replay

app = FastAPI(title="Clinical record run desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Body(BaseModel):
    actions: list[str] = Field(default_factory=list, max_length=80)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/state")
def state(body: Body) -> dict[str, object]:
    try:
        return replay(body.actions)
    except ValueError as e:
        raise HTTPException(422, f"actions: {e}") from e
