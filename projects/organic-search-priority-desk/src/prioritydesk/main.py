import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .readout import Facts, write

MAX_BODY = 64_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

app = FastAPI(title="Organic search priority desk")


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            return JSONResponse({"detail": "The request is too large."}, status_code=413)
    response = await call_next(request)
    response.headers["x-content-type-options"] = "nosniff"
    response.headers["referrer-policy"] = "no-referrer"
    if not request.url.path.startswith("/assets/"):
        response.headers["cache-control"] = "no-cache"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/readout")
async def readout(facts: Facts):
    return await write(facts)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
