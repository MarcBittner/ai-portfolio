import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .model import BadTemplate
from .rules import repair, report
from .sample import TEMPLATE

MAX_BYTES = 200_000
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Cutover gap check", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


async def template(request):
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BYTES:
            raise HTTPException(413, "Template is over 200 KB.")
    try:
        return json.loads(body)
    except (ValueError, RecursionError) as error:
        raise HTTPException(422, f"Not JSON: {str(error)[:120]}") from error


def guarded(function, value):
    try:
        return function(value)
    except BadTemplate as error:
        raise HTTPException(422, str(error)) from error
    except RecursionError as error:
        raise HTTPException(422, "Template is nested too deeply.") from error


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return TEMPLATE


@app.post("/api/check")
async def check_route(request: Request):
    return guarded(report, await template(request))


@app.post("/api/repair")
async def repair_route(request: Request):
    value = await template(request)

    def run(t):
        out, changes = repair(t)
        return {"template": out, "changes": changes, "report": report(out)}

    return guarded(run, value)
