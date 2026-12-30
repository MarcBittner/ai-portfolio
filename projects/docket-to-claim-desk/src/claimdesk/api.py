from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

SITE = Path(__file__).parent / "site"

app = FastAPI(title="Docket to claim desk", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


app.mount("/", StaticFiles(directory=SITE, html=True), name="site")
