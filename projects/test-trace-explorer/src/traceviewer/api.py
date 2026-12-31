from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

STATIC = Path(__file__).parent / "static"
FILES = {"": ("index.html", "text/html"), "app.js": ("app.js", "text/javascript"), "app.css": ("app.css", "text/css")}

app = FastAPI(title="Test trace explorer", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
    return response


@app.get("/health")
def health():
    return {"ok": True}


def page(name: str, kind: str):
    def get():
        return FileResponse(STATIC / name, media_type=kind)

    return get


for route, (name, kind) in FILES.items():
    app.add_api_route("/" + route, page(name, kind), methods=["GET"])
