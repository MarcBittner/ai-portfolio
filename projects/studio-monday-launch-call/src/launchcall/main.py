"""Serves the built page and words the client note. The planning runs in the reader's browser."""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import note

MAX_BODY = 40_000
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                               "img-src 'self' data:; connect-src 'self'; form-action 'none'; base-uri 'none'; "
                               "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


class Draft(BaseModel):
    facts: note.Facts
    text: str = Field(max_length=6_000)


class BodyLimit:
    """Counts what really arrives, because a length header can be missing or wrong."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        chunks, size, more = [], 0, True
        while more and size <= MAX_BODY:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            chunks.append(message.get("body", b""))
            size += len(chunks[-1])
            more = message.get("more_body", False)
        if size > MAX_BODY:
            return await JSONResponse({"detail": "That is too long for one note."}, 413)(scope, receive, send)
        sent = False

        async def again():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": b"".join(chunks), "more_body": False}

        return await self.app(scope, again, send)


def create_app(web: Path) -> FastAPI:
    app = FastAPI(title="Studio Monday launch call", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(BodyLimit)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        answer = await call_next(request)
        answer.headers.update(HEADERS)
        path = request.url.path
        hashed = path.startswith("/assets/") and answer.status_code == 200
        answer.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if hashed else
            "private, no-store" if path.startswith("/api/") else "no-cache")
        return answer

    @app.exception_handler(RequestValidationError)
    async def unreadable(request: Request, e: RequestValidationError):
        first = e.errors()[0]
        where = ".".join(str(x) for x in first["loc"][1:]) or "the request"
        return JSONResponse({"detail": f"{where}: {first['msg']}"[:300]}, 422)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/api/note")
    def write(facts: note.Facts) -> dict:
        return note.write(facts)

    @app.post("/api/check")
    def check(draft: Draft) -> dict:
        return {"checks": note.check(draft.text, draft.facts)}

    if web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    else:
        @app.get("/")
        def not_built() -> JSONResponse:
            return JSONResponse({"detail": "The page is not built yet. Run npm run build in web."}, 404)
    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist")))
