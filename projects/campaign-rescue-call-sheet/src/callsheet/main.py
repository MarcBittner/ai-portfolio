import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

app = FastAPI(title="Campaign rescue call sheet", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    # The page promises that a reader's numbers stay in the browser; this makes the browser enforce it.
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "connect-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'self'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    hashed = request.url.path.startswith("/assets/") and response.status_code == 200
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
    return response


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


# check_dir is off so that the API tests run before the pages are built.
app.mount("/", StaticFiles(directory=WEB, html=True, check_dir=False), name="web")
