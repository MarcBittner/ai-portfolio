import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import service
from .inputs import InputError

MAX_BODY = 4_000_000
KEEP = 64

app = FastAPI(title="Data sprint commitment desk")
_plans: OrderedDict[str, dict] = OrderedDict()
_one_at_a_time = threading.Lock()  # one plan at a time keeps memory flat on a small machine


class BodyLimit:
    """Counts the bytes that arrive, because a client can leave out or misstate the length."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        size = 0

        async def counted():
            nonlocal size
            part = await receive()
            size += len(part.get("body", b""))
            if size > MAX_BODY:
                raise HTTPException(413, "These files are over 4 MB together. Export the last six weeks.")
            return part

        await self.app(scope, counted, send)


app.add_middleware(BodyLimit)


@app.exception_handler(InputError)
def refused(_, e: InputError):
    return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(RequestValidationError)
def not_valid(_, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(x) for x in first["loc"] if x not in ("body", "sprint"))
    return JSONResponse({"detail": f"{where}: {first['msg']}".lstrip(": ")}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return service.sample()


@app.post("/api/plan")
def plan(req: service.Request) -> dict:
    """Nothing a visitor sends is kept. Plans on the sample files are remembered in memory to save time."""
    key = req.model_dump_json() if req.files is None else None
    with _one_at_a_time:
        if key in _plans:
            _plans.move_to_end(key)
            return _plans[key]
        result = service.compute(req)
        if key:
            _plans[key] = result
            while len(_plans) > KEEP:
                _plans.popitem(last=False)
        return result


app.mount("/", StaticFiles(directory=Path(__file__).with_name("static"), html=True))
