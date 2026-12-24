"""HTTP shell. It keeps nothing: the browser holds the cluster, the changes and the progress."""

import json
import os
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import FastAPI, HTTPException
from fastapi import Request as HttpRequest
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from .advise import Request, rehearse
from .cluster import COMMAND, DumpError, Site, read_dump, slim
from .drain import OpError
from .sample import PATH, sample_objects, sample_request

MAX_BYTES = 3 * 1024 * 1024
app = FastAPI(title="Cluster patch window rehearsal")
working = BoundedSemaphore(2)


def _refuse(status, text):
    return HTTPException(status, text)


async def _body(request: HttpRequest):
    size, parts = 0, []
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_BYTES:
            raise _refuse(413, "The dump is larger than 3 MB. Export fewer namespaces, but keep every pod on the nodes you patch.")
        parts.append(chunk)
    try:
        return b"".join(parts).decode()
    except UnicodeDecodeError:
        raise _refuse(422, "This is not a text file.") from None


def _work(job, *args):
    if not working.acquire(timeout=20):
        raise _refuse(429, "Other visitors are rehearsing right now. Try again in a few seconds.")
    try:
        return job(*args)
    except (DumpError, OpError) as e:
        raise _refuse(422, str(e)) from None
    finally:
        working.release()


@lru_cache(64)
def _sample_answer(request_json):
    return json.dumps(rehearse(sample_objects(), Request.model_validate_json(request_json)))


def _import(text):
    objects = slim(read_dump(text))
    site = Site(objects)
    return {"objects": objects, "nodes": len(site.nodes), "pods": len(site.raw_pods), "notes": site.notes()}


def _rehearse(objects, request):
    if objects is None:
        return _sample_answer(request.model_dump_json(exclude_none=True))
    return json.dumps(rehearse(slim(objects), request))


@app.exception_handler(RequestValidationError)
async def _invalid(_, e):
    return JSONResponse({"detail": e.errors()[0]["msg"]}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"request": sample_request(), "command": COMMAND}


@app.get("/api/sample.yaml")
def sample_file():
    return FileResponse(PATH, media_type="application/yaml", filename="sample-site.yaml")


@app.post("/api/import")
async def import_dump(request: HttpRequest):
    return await run_in_threadpool(_work, _import, await _body(request))


@app.post("/api/rehearse")
async def rehearse_window(request: HttpRequest):
    try:
        data = json.loads(await _body(request))
        objects, wanted = data.get("objects"), Request.model_validate(data.get("request") or {})
    except ValidationError as e:
        first = e.errors()[0]
        raise _refuse(422, f"{'.'.join(map(str, first['loc']))}: {first['msg'].removeprefix('Value error, ')}") from None
    except (ValueError, AttributeError, RecursionError):
        raise _refuse(422, "The request is not valid JSON.") from None
    if objects is not None and not (isinstance(objects, list) and all(isinstance(o, dict) for o in objects)):
        raise _refuse(422, "objects must be a list of Kubernetes objects.")
    return Response(await run_in_threadpool(_work, _rehearse, objects, wanted), media_type="application/json")


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web/dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
