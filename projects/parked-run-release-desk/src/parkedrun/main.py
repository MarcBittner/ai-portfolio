import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .desk import check, take_advice
from .plan import BadInput
from .samples import FILES, SAMPLES, load

MAX_BODY = 3_000_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

app = FastAPI(title="Parked run release desk")


class Fix(BaseModel):
    finding: str = Field(max_length=400)
    option: str = Field(max_length=20)


class Release(BaseModel):
    sample: str | None = None
    plan: dict | None = None
    contracts: dict | None = None
    runs: dict | None = None
    window: str | None = Field(default=None, max_length=40)
    advise: bool = False
    fixes: list[Fix] = Field(default_factory=list, max_length=30)


def refuse(status, text):
    return JSONResponse({"error": text}, status_code=status)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = 0
        parts = []
        async for part in request.stream():
            size += len(part)
            if size > MAX_BODY:
                return refuse(413, "The three files together may be 3 MB. Use the command line for a larger release.")
            parts.append(part)
        request._body = b"".join(parts)
    return await call_next(request)


@app.exception_handler(BadInput)
async def bad_input(_, error):
    return refuse(422, str(error))


@app.exception_handler(RequestValidationError)
async def bad_shape(_, error):
    first = error.errors()[0]
    return refuse(
        422, f"The request cannot be read at {'.'.join(map(str, first['loc'][1:])) or 'its body'}: {first['msg']}"[:300]
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/samples/{name}/{part}")
def sample(name: str, part: str):
    if name not in SAMPLES or part not in FILES:
        return refuse(404, "There is no such sample file.")
    return FileResponse(SAMPLES[name] / f"{part}.json", filename=f"{name}-{part}.json")


@lru_cache(maxsize=64)
def check_sample(decide, name, window, fixes):
    return decide(*load(name), window, fixes)


@app.post("/api/check")
def run_check(body: Release):
    decide = take_advice if body.advise else check
    fixes = tuple((f.finding, f.option) for f in body.fixes)
    if body.sample is not None:
        if body.sample not in SAMPLES:
            return refuse(422, "sample must be production or staging")
        return check_sample(decide, body.sample, body.window, fixes)
    if body.plan is None or body.contracts is None or body.runs is None:
        return refuse(422, "All three files are needed: plan, contracts and runs.")
    try:
        return decide(body.plan, body.contracts, body.runs, body.window, fixes)
    except BadInput:
        raise
    except (LookupError, TypeError, ValueError, AttributeError, RecursionError, OverflowError) as error:
        return refuse(422, f"One of the files has a part this desk cannot read ({type(error).__name__}: {error})"[:300])


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
