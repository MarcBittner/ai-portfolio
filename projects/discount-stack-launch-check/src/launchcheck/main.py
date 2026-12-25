"""Serves the built page. The carts and the function code stay in the visitor's browser."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
# wasm-unsafe-eval lets the page start QuickJS. JavaScript eval stays off, and the page may not contact any server.
CSP = (
    "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self'; connect-src 'none'; form-action 'none'; base-uri 'none'"
)

NOT_FOUND = (
    '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
    '<title>No page here</title><body style="font:18px system-ui;margin:2rem"><h1>There is no page at this address</h1>'
    '<p><a href="/">Open the launch check</a></p></body></html>'
)


class Headers:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                extra = {"content-security-policy": CSP, "x-content-type-options": "nosniff", "referrer-policy": "no-referrer"}
                if not scope["path"].startswith("/assets/"):
                    extra["cache-control"] = "no-cache"
                message["headers"] = [*message["headers"], *((k.encode(), v.encode()) for k, v in extra.items())]
            await send(message)

        await self.app(scope, receive, with_headers)


def create_app(web: Path = WEB) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(Headers)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.exception_handler(404)
    async def not_found(request: Request, error: Exception) -> HTMLResponse:
        return HTMLResponse(NOT_FOUND, status_code=404)

    if web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True))
    return app


app = create_app()
