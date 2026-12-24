from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import ai, rules, samples
from .models import Deal

WEB = Path(__file__).parent / "web"
MAX_BODY = 100_000
app = FastAPI(title="SOW promise check")


@app.middleware("http")
async def limit_body(request: Request, call_next):
    length = request.headers.get("content-length", "")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY):
        return JSONResponse({"detail": "Send less than 100 KB, with a Content-Length."}, status_code=413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def explain(_: Request, exc: RequestValidationError):
    # The default body echoes the input back and can fail to serialise; a sentence is enough.
    parts = []
    for e in exc.errors()[:4]:
        where = " ".join(str(x) for x in e["loc"] if x != "body")
        parts.append(f"{where or 'input'}: {e['msg']}")
    return JSONResponse({"detail": "; ".join(parts)}, status_code=422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/samples")
def sample_deals():
    return samples.SAMPLES


@app.post("/api/check")
def check(deal: Deal):
    return rules.check(deal)


@app.post("/api/draft")
def draft(deal: Deal):
    return ai.draft(deal)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
