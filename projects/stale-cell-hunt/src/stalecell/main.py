import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

STATIC = Path(os.environ.get("STATIC_DIR") or Path(__file__).parent / "static")

# The page runs code that the visitor typed. It may calculate, but it may not talk to another server.
POLICY = ("default-src 'none'; script-src 'self' 'unsafe-eval' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'; "
          "style-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'self'")

app = FastAPI(title="Stale cell hunt", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    built = request.url.path.startswith("/static/assets/") and response.status_code == 200
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if built else "no-cache"
    response.headers["Content-Security-Policy"] = POLICY
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(404)
async def not_found(request: Request, _):
    if "text/html" not in request.headers.get("accept", ""):
        return JSONResponse({"error": "There is nothing at this address."}, 404)
    return HTMLResponse("<!doctype html><html lang=en><meta name=viewport content='width=device-width'><title>Page not found</title>"
                        "<h1>There is no page at this address</h1><p><a href=\"/\">Open the stale cell hunt</a></p></html>", 404)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.api_route("/", methods=["GET", "HEAD"])
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC, check_dir=False), name="static")
