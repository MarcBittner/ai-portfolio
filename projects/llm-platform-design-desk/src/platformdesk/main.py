from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from . import artifacts, model
from .model import Discovery

app = FastAPI(title="LLM platform design desk", docs_url=None, redoc_url=None, openapi_url=None)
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
    return Discovery().model_dump()


@app.post("/api/design")
def design(d: Discovery):
    r = model.design(d)
    return r | {"files": artifacts.files(d, r)}
