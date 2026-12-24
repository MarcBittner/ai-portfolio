import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles

DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))

app = FastAPI(title="PHI cluster savings gate", docs_url=None, redoc_url=None, openapi_url=None)

# Pasted manifests must stay in the tab: the page may load its own files and talk to nothing else.
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; connect-src 'none'; base-uri 'none'; form-action 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


@app.middleware("http")
async def protect(request, call_next):
    response = await call_next(request)
    response.headers.update(HEADERS)
    return response


@app.get("/health")
def health() -> PlainTextResponse:
    return PlainTextResponse("ok")


app.mount("/", StaticFiles(directory=DIST, html=True, check_dir=False))
