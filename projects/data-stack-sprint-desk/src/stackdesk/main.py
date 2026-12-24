import os
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

import anyio
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, ValidationError

from . import note
from .changes import Refused, change_set
from .inputs import FILES, Facts, InputError, build_facts
from .plan import Choices, make_plan
from .sample_data import sample_files

BIGGEST = 8 * 1024 * 1024
slots = anyio.CapacityLimiter(2)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await anyio.to_thread.run_sync(sample_facts)
    yield


app = FastAPI(title="Data stack sprint desk", lifespan=lifespan)


class Ask(BaseModel):
    """The browser holds the visitor's files and choices and sends them each time. The server keeps neither."""
    model_config = ConfigDict(extra="forbid")
    files: dict[str, str] = {}
    choices: Choices = Choices()


@lru_cache(maxsize=1)
def sample_facts() -> Facts:
    return build_facts(sample_files())


async def read(request: Request) -> Ask:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > BIGGEST:
            raise HTTPException(413, "The files are larger than 8 MB together. Export fewer days.")
    try:
        ask = Ask.model_validate_json(bytes(body) or b"{}")
    except ValidationError as e:
        first = e.errors()[0]
        raise HTTPException(422, f"{'.'.join(map(str, first['loc'])) or 'request'}: {first['msg']}") from None
    if unknown := set(ask.files) - set(FILES):
        raise HTTPException(422, f"Not one of the six files: {', '.join(sorted(unknown))}")
    return ask


def work(ask: Ask) -> tuple[Facts, dict]:
    facts = build_facts({**sample_files(), **ask.files}) if ask.files else sample_facts()
    return facts, make_plan(facts, ask.choices)


async def run(job, *args):
    return await anyio.to_thread.run_sync(job, *args, limiter=slots)


@app.exception_handler(InputError)
async def bad_input(_: Request, e: InputError):
    return JSONResponse({"detail": str(e), "problems": e.problems}, 422)


@app.exception_handler(Refused)
async def refused(_: Request, e: Refused):
    return JSONResponse({"detail": str(e)}, 409)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/api/plan")
async def plan(request: Request) -> dict:
    return (await run(work, await read(request)))[1]


@app.post("/api/change-set")
async def changes(request: Request) -> dict:
    ask = await read(request)
    return await run(lambda: change_set(*work(ask)))


@app.post("/api/note")
async def write_note(request: Request) -> dict:
    _, made = await run(work, await read(request))
    # A slow model must not hold one of the two planning slots.
    return await anyio.to_thread.run_sync(note.write, made)


@app.get("/api/sample/{name}")
def sample(name: str) -> Response:
    if name not in FILES:
        raise HTTPException(404, "No such file")
    return Response(sample_files()[name], media_type="text/plain; charset=utf-8",
                    headers={"content-disposition": f'attachment; filename="{name}"'})


STATIC = Path(os.environ.get("STATIC_DIR", Path(__file__).parent / "static"))
app.mount("/", StaticFiles(directory=STATIC, html=True, check_dir=False), name="static")
