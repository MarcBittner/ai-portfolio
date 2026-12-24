"""HTTP layer: the samples, the two calculations, and the built front end."""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from . import samples
from .errors import InputError
from .service import Request, assess, run_own

MAX_BODY = 600_000


class BodyLimit:
    """Refuses a large body while it arrives, before it is held in memory."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        size = 0

        async def counted():
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > MAX_BODY:
                raise HTTPException(413, "too much text: 600 kB is the limit for all boxes together")
            return message

        return await self.app(scope, counted, send)


app = FastAPI(title="Hotfix hold check")
app.add_middleware(BodyLimit)


BOXES = {"fix": "The fix", "argo": "Argo CD objects", "git": "Git manifests", "live": "Live objects",
         "previous": "Previous Git manifests", "policy": "Boundary policy", "runbook": "Runbook"}


class OwnRunbook(Request):
    runbook: str = Field(max_length=20_000)


def _refuse(text):
    return JSONResponse({"error": text}, status_code=422)


@app.exception_handler(InputError)
async def bad_input(_, exc):
    return _refuse(str(exc))


@app.exception_handler(HTTPException)
async def refused(_, exc):
    return JSONResponse({"error": str(exc.detail)}, status_code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def bad_request(_, exc):
    first = exc.errors()[0]
    where = ".".join(str(p) for p in first["loc"] if p != "body")
    if first["type"] == "string_too_long":
        return _refuse(f"{BOXES.get(where, where)}: more than {first['ctx']['max_length'] // 1000} kB")
    return _refuse(f"{where or 'request'}: {first['msg']}")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/incidents")
def incidents():
    return samples.listing()


@app.post("/api/assess")
def post_assess(req: Request):
    return _guard(assess, req)


@app.post("/api/run")
def post_run(req: OwnRunbook):
    return _guard(run_own, req, req.runbook)


def _guard(fn, *args):
    """Kubernetes would reject a manifest whose fields have the wrong type; here it surfaces as a type error."""
    try:
        return fn(*args)
    except (AttributeError, TypeError, KeyError, RecursionError, OverflowError) as e:
        raise InputError("a field in the manifests has an unexpected type, for example a list where Kubernetes "
                         f"expects a map ({type(e).__name__}: {str(e)[:120]})") from e


_dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True))
