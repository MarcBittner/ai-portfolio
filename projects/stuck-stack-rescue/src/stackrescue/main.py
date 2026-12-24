import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import samples
from .engine import analyse, check_next_deploy
from .errors import InputError

MAX_BODY = 4_000_000

app = FastAPI(title="Stuck stack rescue")


class LimitBody:
    """Counts bytes as they arrive, because a Content-Length header can be missing or wrong."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.inner(scope, receive, send)
        seen = 0

        async def counted():
            nonlocal seen
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > MAX_BODY:
                raise HTTPException(413, "That is over 4 MB. Paste only the events of the last update.")
            return message

        await self.inner(scope, counted, send)


app.add_middleware(LimitBody)


class Pair(BaseModel):
    before: str = ""
    attempted: str = ""


class Round(BaseModel):
    skip: list[str] = Field(default_factory=list, max_length=500)
    done: list[str] = Field(default_factory=list, max_length=500)


class Problem(BaseModel):
    events: str
    templates: dict[str, Pair] = Field(default_factory=dict, max_length=50)
    rounds: list[Round] = Field(default_factory=list, max_length=20)
    draft: Round | None = None


class NextDeploy(Problem):
    candidates: dict[str, str] = Field(default_factory=dict, max_length=50)


@app.exception_handler(InputError)
def refused(_: Request, err: InputError) -> JSONResponse:
    return JSONResponse({"detail": str(err).encode("utf-8", "replace").decode()}, 422)


@app.exception_handler(RequestValidationError)
def wrong_shape(_: Request, err: RequestValidationError) -> JSONResponse:
    where = ".".join(str(p) for p in err.errors()[0]["loc"])
    return JSONResponse({"detail": f"The request does not have the expected shape, at {where[:80]!r}."}, 422)


def _answer(result: dict) -> Response:
    """JSON can carry half a Unicode character, which UTF-8 cannot; it becomes a question mark."""
    return Response(json.dumps(result, ensure_ascii=False).encode("utf-8", "replace"), media_type="application/json")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/samples")
def list_samples() -> list[dict]:
    return [{"id": k, "title": v} for k, v in samples.TITLES.items()]


@app.get("/api/samples/{name}")
def one_sample(name: str) -> dict:
    try:
        return samples.load(name)
    except KeyError:
        raise HTTPException(404, "No such example") from None


def _plain(p: Problem) -> tuple:
    return p.events, {k: v.model_dump() for k, v in p.templates.items()}, [r.model_dump() for r in p.rounds]


@app.post("/api/analyse")
def post_analyse(p: Problem) -> Response:
    return _answer(analyse(*_plain(p), p.draft.model_dump() if p.draft else None))


@app.post("/api/next-deploy")
def post_next_deploy(p: NextDeploy) -> Response:
    return _answer(check_next_deploy(*_plain(p), p.candidates))


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
