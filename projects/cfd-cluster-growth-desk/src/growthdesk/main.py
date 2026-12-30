from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from . import artifacts, model
from .model import Cluster

app = FastAPI(title="CFD cluster growth desk", docs_url=None, redoc_url=None, openapi_url=None)
STATIC = Path(__file__).parent / "static"
MAX_BODY = 4_000


@app.middleware("http")
async def limit_and_headers(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY):
        return JSONResponse({"detail": "request too large"}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/defaults")
def defaults():
    return Cluster().model_dump()


@app.post("/api/ladder")
def ladder(c: Cluster):
    return {"rungs": model.ladder(c), "files": artifacts.files(c)}


@app.post("/api/fix")
def fix(c: Cluster):
    return model.fix(c)
