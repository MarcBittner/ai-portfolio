import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

SAFETY = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'self'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


GONE = (
    '<!doctype html><html lang="en"><meta name="viewport" content="width=device-width">'
    '<title>Page not found</title><p>There is no page here. <a href="/">Open the release promise desk</a></p></html>'
)


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(title="Release promise desk", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers.update(SAFETY)
        # Files under /assets carry a hash in their name. The page itself must always be asked for again.
        hashed = request.url.path.startswith("/assets/") and response.status_code == 200
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
        return response

    @app.exception_handler(404)
    async def gone(request, error):
        return HTMLResponse(GONE, status_code=404)

    @app.get("/health")
    def health():
        built = (dist / "index.html").is_file()
        return JSONResponse({"status": "ok" if built else "page not built"}, status_code=200 if built else 500)

    @app.get("/")
    def page():
        return FileResponse(dist / "index.html")

    app.mount("/assets", StaticFiles(directory=dist / "assets", check_dir=False), name="assets")
    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist")))
