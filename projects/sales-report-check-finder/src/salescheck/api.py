from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from salescheck.checks import CHECKS, Shop

STATIC = Path(__file__).parent / "static"
CheckId = Literal["quiet", "repeat", "price", "lines", "takings"]
assert set(CheckId.__args__) == {c.id for c in CHECKS}

app = FastAPI(title="Sales report check finder", docs_url=None, redoc_url=None)


class Choice(BaseModel):
    keep: list[CheckId] | None = Field(default=None, max_length=len(CHECKS))


@lru_cache(maxsize=1)
def shop() -> Shop:
    return Shop()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "rows": shop().sample()["rows"]}


@app.get("/api/data")
def sample() -> dict:
    return shop().sample()


@app.post("/api/run")
def run(choice: Choice) -> dict:
    # Nothing is stored: the kept checks travel with each request, so visitors cannot affect each other.
    return shop().run(choice.keep)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
