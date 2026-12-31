"""Web service: sample parts, STEP analysis and the page."""
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import analyze, parts, step

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
BUSY = threading.BoundedSemaphore(2)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = ("default-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
                                                   "object-src 'none'")
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/samples")
def samples():
    return {"samples": parts.SAMPLES, "fields": [{"key": k, "min": v[0], "max": v[1], "label": v[2]}
                                                 for k, v in parts.FIELDS.items()]}


def _fail(status, message):
    return JSONResponse({"error": message}, status_code=status)


def _run(body):
    text = _text(body)
    if text in READY:
        return READY[text].result()
    if not BUSY.acquire(timeout=10):
        return None
    try:
        return _answer(text)
    finally:
        BUSY.release()


def _text(body):
    if "step" in body:
        if not isinstance(body["step"], str):
            raise step.StepError("step must be the text of a STEP file")
        text = body["step"]
    else:
        params = body.get("params")
        if not isinstance(params, dict):
            raise parts.PartError("send params (a sample part) or step (the text of a file)")
        text = parts.step_text(params)
    return text


def _answer(text):
    result = analyze.analyze(text)
    result["record"] = analyze.record(result)
    result["step"] = text
    return JSONResponse(result)


_AT_START = ThreadPoolExecutor(1)
READY = {text: _AT_START.submit(_answer, text) for text in map(parts.step_text, parts.SAMPLES.values())}


@app.post("/api/analyze")
async def analyse(request: Request):
    raw = b""
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > step.MAX_BYTES + 50_000:
            return _fail(413, f"file is over {step.MAX_BYTES // 1000} kB")
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        return _fail(400, "send JSON")
    if not isinstance(body, dict):
        return _fail(400, "send a JSON object")
    try:
        result = await run_in_threadpool(_run, body)
    except (parts.PartError, step.StepError) as exc:
        return _fail(422, str(exc))
    return result if result is not None else _fail(503, "the reader is busy; try again in a moment")


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
