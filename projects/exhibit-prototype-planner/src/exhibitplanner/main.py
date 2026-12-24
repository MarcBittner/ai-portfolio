import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

POLICY = (
    "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; "
    "connect-src 'self'; object-src 'none'; base-uri 'none'"
)


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(title="Exhibit prototype planner", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        hashed = request.url.path.startswith("/assets/") and response.status_code == 200
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
        return response

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.mount("/", StaticFiles(directory=dist, html=True, check_dir=False), name="web")
    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist")))
