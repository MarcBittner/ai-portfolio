from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import iam, review, world

WEB = Path(__file__).resolve().parents[2] / "web"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class Ask(BaseModel):
    tenant: str = Field(max_length=40)
    columns: dict[str, list[str]] = Field(max_length=8)
    end: str = Field(max_length=10)
    policy: str | None = Field(default=None, max_length=iam.LIMIT)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > 20000:
            return JSONResponse({"error": "The request is too large."}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(review.RequestError)
@app.exception_handler(iam.PolicyError)
async def refused(_, error):
    return JSONResponse({"error": str(error)}, status_code=400)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/start")
def start():
    return {"tenants": world.TENANTS, "tables": world.TABLES, "default": world.DEFAULT,
            "end": (datetime.now(UTC).date() + timedelta(days=90)).isoformat(),
            "other": world.OTHER_USER, "arns": {i: world.arn(i, "USER") for i in world.INSTANCES}}


@app.post("/api/review")
def run(ask: Ask):
    return review.review(ask.tenant, ask.columns, ask.end, ask.policy)
