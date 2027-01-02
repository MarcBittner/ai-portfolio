import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse

from .buyers import PRICES
from .report import report

app = FastAPI(title="New service price odds", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"
REFUSAL = f"The field price must be one of {', '.join(str(p) for p in PRICES)} (whole dollars)."


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.post("/api/quarter")
async def work_out(request: Request):
    raw = b""
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > 1000:
            return JSONResponse({"error": REFUSAL}, status_code=422)
    try:
        price = json.loads(raw)["price"]
    except (ValueError, KeyError, TypeError, RecursionError):
        price = None
    if type(price) is not int or price not in PRICES:
        return JSONResponse({"error": REFUSAL}, status_code=422)
    return await run_in_threadpool(report, price)
