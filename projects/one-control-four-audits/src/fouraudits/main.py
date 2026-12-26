"""Every request carries the whole book, so the server keeps nothing between visitors or restarts."""
import os
import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from . import register
from .engine import assess
from .model import Book, Strict
from .sample import FRIDAY, FRIDAY_AS_OF, readings, sample

MAX_BODY = 600_000
PLAIN = {"missing": "this is missing", "extra_forbidden": "this name is not known here", "model_type": "this is not a book. Press Show this book to see the form",
         "model_attributes_type": "this is not a book. Press Show this book to see the form"}
working = threading.Semaphore(2)


class Pasted(Strict):
    text: str
    book: Book


class TooBig:
    """Stops reading a body at the limit, whatever its header says."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.inner(scope, receive, send)
        parts, size, more = [], 0, True
        while more:
            m = await receive()
            if m["type"] != "http.request":
                return None
            parts.append(m.get("body", b""))
            size += len(parts[-1])
            more = m.get("more_body", False)
            if size > MAX_BODY:
                return await JSONResponse({"problems": ["This is too large. The limit is 600 KB."]}, 413)(scope, receive, send)
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": b"".join(parts), "more_body": False}
        return await self.inner(scope, replay, send)


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(title="One control, four audits")
    app.add_middleware(TooBig)

    @app.exception_handler(register.RegisterError)
    def register_error(_: Request, e: register.RegisterError):
        return JSONResponse({"problems": e.problems}, 422)

    @app.exception_handler(RequestValidationError)
    def bad_input(_: Request, e: RequestValidationError):
        problems = []
        for x in e.errors()[:8]:
            where = " > ".join(str(p) for p in x["loc"][1:] if p != "book")
            said = PLAIN.get(x["type"], x["msg"].removeprefix("Value error, "))
            problems.append(f"{where}: {said}" if where else said[:1].upper() + said[1:])
        return JSONResponse({"problems": problems}, 422)

    @app.exception_handler(404)
    def not_found(request: Request, _: HTTPException):
        if request.method == "GET" and not request.url.path.startswith(("/api/", "/assets/")):
            return RedirectResponse("/")
        return JSONResponse({"problems": ["There is nothing at this address."]}, 404)

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/api/sample")
    def get_sample():
        return {"book": sample(), "friday": {"as_of": FRIDAY_AS_OF, "evidence": readings(FRIDAY)}}

    @app.post("/api/assess")
    def post_assess(book: Book):
        with working:
            return assess(book)

    @app.post("/api/register")
    def post_register(pasted: Pasted):
        return {"evidence": register.read(pasted.text, pasted.book)}

    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist")))
