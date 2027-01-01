"""Serves the page. The landings run in the visitor's browser; the server only holds the files."""

import base64
import binascii
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .ed25519 import verify

STATIC = Path(__file__).parent / "static"
HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; style-src 'self'; "
        "img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-cache",
}
TYPES = {".wasm": "application/wasm", ".js": "text/javascript"}


class Signed(BaseModel):
    list_text: str = Field(max_length=4000)
    signature: str = Field(max_length=100)


class Files(StaticFiles):
    def file_response(self, full_path, *args, **kwargs):
        response = super().file_response(full_path, *args, **kwargs)
        kind = TYPES.get(Path(full_path).suffix)
        if kind:
            response.headers["content-type"] = kind
        return response


def create_app() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def secure_headers(request, call_next):
        response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.post("/api/check-signature")
    def check_signature(body: Signed):
        """For a browser without Ed25519. The key is the one shipped with the page, never one from the request."""
        key = base64.b64decode((STATIC / "builds/public-key.txt").read_text())
        try:
            signature = base64.b64decode(body.signature, validate=True)
            message = body.list_text.encode()
        except (binascii.Error, ValueError, UnicodeError) as error:
            raise HTTPException(422, "not a signature and a list") from error
        return {"valid": verify(key, signature, message)}

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", Files(directory=STATIC), name="static")
    return app


app = create_app()
