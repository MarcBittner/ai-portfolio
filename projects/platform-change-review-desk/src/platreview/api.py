from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .review import BadPlan, review
from .samples import SAMPLES, plan_for

MAX_BODY = 400_000
STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Platform change review desk", version="0.1.0")


class ReviewRequest(BaseModel):
    plan: dict
    fixes: list[str] = Field(default_factory=list, max_length=100)


@app.middleware("http")
async def limit(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY or "chunked" in request.headers.get("transfer-encoding", "")):
        return JSONResponse({"detail": f"body: larger than {MAX_BODY} bytes"}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, error: RequestValidationError):
    first = error.errors()[0]
    where = ".".join(str(p) for p in first["loc"][1:]) or "body"
    return JSONResponse({"detail": f"{where}: {first['msg']}"}, status_code=422)


@app.get("/health")
def healthz():
    return {"status": "ok"}


@app.get("/api/samples")
def samples():
    return [{"key": k, "title": title, "story": story, "plan": plan_for(k)} for k, (title, story, _) in SAMPLES.items()]


@app.post("/api/review")
def run_review(request: ReviewRequest):
    try:
        return review(request.plan, request.fixes)
    except BadPlan as error:
        raise HTTPException(422, str(error)) from error


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
