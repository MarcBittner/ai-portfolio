"""Serves the page and answers its questions. Nothing is kept: each question brings its own tables."""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import agent, inputs
from .decide import Order, decide, judge

MAX_BODY = 1_200_000
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                               "img-src 'self' data:; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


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
            return await JSONResponse({"detail": "The tables are too large. 1.2 MB together is the limit."}, 413)(scope, receive, send)
        sent = False

        async def again():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": b"".join(chunks), "more_body": False}

        return await self.app(scope, again, send)


def create_app(web: Path) -> FastAPI:
    app = FastAPI(title="Revenue number agent gate", docs_url=None, redoc_url=None, openapi_url=None)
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
        limit = first.get("ctx", {}).get("max_length")
        said = f"This is too long. The limit is {limit:,}." if limit else first["msg"] + "."
        return JSONResponse({"detail": f"{where}: {said}"[:300]}, 422)

    @app.exception_handler(inputs.InputError)
    async def wrong_input(request: Request, e: inputs.InputError):
        return JSONResponse({"detail": str(e)[:400]}, 422)

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/sample")
    def sample() -> dict:
        return inputs.sample()

    @app.get("/api/sql")
    def sql() -> dict:
        return {f.stem: f.read_text() for f in sorted((inputs.HERE / "sql").glob("*.sql"))}

    @app.post("/api/decide")
    def answer(order: Order) -> dict:
        return decide(order)

    @app.post("/api/propose")
    def propose(order: Order) -> dict:
        got = agent.propose(order)
        return {**got, "writes": judge(order, got["writes"])}

    if web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    else:
        @app.get("/")
        def not_built() -> JSONResponse:
            return JSONResponse({"detail": "The page is not built yet. Run npm run build in web."}, 404)
    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist")))
