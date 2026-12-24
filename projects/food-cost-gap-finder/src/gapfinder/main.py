import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as AnyHTTPException

from . import notes

app = FastAPI(title="Food cost gap finder", docs_url=None, redoc_url=None)
MAX_BODY = 2_000_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


@app.exception_handler(RequestValidationError)
async def plain_error(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    if first["type"] == "string_too_long" and len(first["loc"]) == 4:
        _, part, i, field = first["loc"]
        return JSONResponse({"detail": f"{part.rstrip('s').title()} {i + 1}: the {field.replace('_', ' ')} is longer than "
                                       f"{first['ctx']['max_length']} characters."}, status_code=422)
    where = " ".join(str(p) for p in first["loc"] if p != "body")
    return JSONResponse({"detail": f"{where or 'The request'}: {first['msg']}"}, status_code=422)


@app.exception_handler(AnyHTTPException)
async def wrong_address(request: Request, e: AnyHTTPException):
    if e.status_code == 404 and not request.url.path.startswith("/api/"):
        return HTMLResponse('<!doctype html><html lang="en"><meta name="viewport" content="width=device-width, initial-scale=1">'
                            '<title>Page not found</title><body style="font:18px system-ui;margin:2rem"><h1>There is no page here</h1>'
                            '<p><a href="/">Open the food cost gap finder</a></p></body></html>', status_code=404)
    return JSONResponse({"detail": e.detail}, status_code=e.status_code)


class SizeLimit:
    """Stops reading a body at the limit, also when the sender does not say how long it is."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD"):
            return await self.app(scope, receive, send)
        parts, size, more = [], 0, True
        while more:
            m = await receive()
            if m["type"] != "http.request":
                return
            parts.append(m.get("body", b""))
            size, more = size + len(parts[-1]), m.get("more_body", False)
            if size > MAX_BODY:
                refusal = JSONResponse({"detail": "The request is too large. Send fewer or shorter notes."}, status_code=413)
                return await refusal(scope, receive, send)
        whole = [{"type": "http.request", "body": b"".join(parts), "more_body": False}]

        async def replay():
            return whole.pop() if whole else await receive()

        await self.app(scope, replay, send)


app.add_middleware(SizeLimit)


@app.get("/health")
def health():
    return {"status": "ok", "model": "set" if os.environ.get("LLM_GATEWAY_URL") else "none"}


@app.post("/api/read-notes")
def read_notes(req: notes.Request):
    if len(req.notes) > 200 or len(req.items) > 500 or len(req.stores) > 200:
        raise HTTPException(422, "At most 200 notes, 500 items and 200 stores can be read at once.")
    return notes.read(req)


if (WEB / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
