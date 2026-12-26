import json
import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, StringConstraints, model_validator

from .desk import Desk
from .files import Refused

HERE = Path(__file__).parent
DIST = Path(os.environ.get("WEB_DIST", HERE.parent.parent / "web" / "dist"))
MAX_BODY = 900_000
app = FastAPI(title="Platform cold start desk", docs_url=None, redoc_url=None, openapi_url=None)

Kind = Literal["exempt", "ignore", "direct", "move", "secret", "nowait"]
Name = Annotated[str, StringConstraints(max_length=80, strip_whitespace=True)]
Id = Annotated[str, StringConstraints(max_length=700)]


class PersonIn(BaseModel):
    name: Annotated[Name, Field(min_length=1)]
    knows: list[Literal["security", "egress", "registry", "secrets", "discovery"]] = Field(max_length=5)
    free: float = Field(ge=0, le=7)
    nights: int = Field(ge=0, le=7)
    project: Name = ""
    days: float = Field(ge=0, le=7)


class ProjectIn(BaseModel):
    name: Annotated[Name, Field(min_length=1)]
    week_cost: float = Field(ge=0, le=1e9)
    copies: bool


class FixIn(BaseModel):
    days: float = Field(ge=0.5, le=30)
    allowed: bool


class Ask(BaseModel):
    files: Annotated[str, StringConstraints(max_length=400_000)]
    seconds: Annotated[str, StringConstraints(max_length=40_000)] = ""
    people: list[PersonIn] = Field(max_length=12)
    projects: list[ProjectIn] = Field(max_length=8)
    fixes: dict[Kind, FixIn] = Field(min_length=6)
    max_nights: int = Field(ge=0, le=7)
    target_minutes: float = Field(ge=1, le=1440)
    boot_host: str = Field(default="", max_length=120, pattern=r"^([a-z0-9]([a-z0-9.-]*[a-z0-9])?(:\d{2,5})?)?$")
    chosen: list[Id] = Field(default_factory=list, max_length=400)
    hard: list[Id] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def names_differ(self):
        for what in (self.people, self.projects):
            if len({x.name for x in what}) < len(what):
                raise ValueError("Two people or two projects have the same name.")
        return self


WRONG = {
    "files": "The manifests are too long. This demo takes 400 KB.",
    "seconds": "The start times are too long. This demo takes 40 KB.",
    "max_nights": "Paged nights allowed: enter a whole number from 0 to 7.",
    "target_minutes": "All back within: enter a number of minutes from 1 to 1440.",
    "boot_host": "Outside registry: write the host name alone, such as boot.example.net.",
    "free": "free days: enter a number from 0 to 7.",
    "nights": "nights paged: enter a whole number from 0 to 7.",
    "days": "days on the project: enter a number from 0 to 7.",
    "week_cost": "cost: enter a number from 0 to 1,000,000,000.",
}


def in_words(where: tuple) -> str:
    """Names a refused field the way the page names it."""
    if where and where[0] == "fixes":
        return "Days for a kind of change: enter a number from 0.5 to 30."
    if len(where) > 2 and where[0] in ("people", "projects") and where[2] in WRONG:
        return f"{'Team' if where[0] == 'people' else 'Projects'}, row {where[1] + 1}, {WRONG[where[2]]}"
    return WRONG.get(where[0] if where else "", "The server cannot read this request. Press Reset sample data and try again.")


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            return JSONResponse({"error": "That is more text than this demo takes (900 KB)."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.exception_handler(Refused)
async def refused(_: Request, e: Refused):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def malformed(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    if first["type"] == "value_error":
        return JSONResponse({"error": str(first["ctx"]["error"])}, 422)
    return JSONResponse({"error": in_words(first["loc"][1:])}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    here = HERE / "samples"
    return json.loads((here / "team.json").read_text()) | {"files": (here / "platform.yaml").read_text(), "seconds": (here / "seconds.csv").read_text()}


@app.post("/api/plan")
def plan(q: Ask):
    return Desk(q).answer()


@app.get("/{path:path}")
def page(path: str):
    if path.startswith("api/"):
        return JSONResponse({"error": "There is no such address."}, 404)
    target = (DIST / path).resolve()
    if path and target.is_file() and target.is_relative_to(DIST.resolve()):
        return FileResponse(target, headers={"cache-control": "public, max-age=31536000, immutable"} if path.startswith("assets/") else {})
    if not (DIST / "index.html").is_file():
        return JSONResponse({"error": "The page is not built. Run npm run build in web."}, 404)
    return FileResponse(DIST / "index.html", headers={"cache-control": "no-cache"})
