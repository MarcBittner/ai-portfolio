"""Hands out the page and the checker. The audit itself runs in the visitor's browser."""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

WEB = Path(__file__).parent / "web"
app = FastAPI(title="Kubernetes task grader audit")


@app.middleware("http")
async def fresh(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/checker.wasm")
def checker() -> FileResponse:
    packed = WEB / "checker.wasm.gz"
    if not packed.is_file():
        raise HTTPException(404, "The checker has not been built. See Run it in the README.")
    return FileResponse(packed, media_type="application/wasm", headers={"Content-Encoding": "gzip"})


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
