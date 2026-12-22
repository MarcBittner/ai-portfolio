import gzip
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

STATIC = Path(__file__).parent / "static"
PLAY = STATIC / "play"
TYPES = {"index.wasm": "application/wasm", "index.pck": "application/octet-stream"}

app = FastAPI(title="Generated-art game level")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/pipeline")
def pipeline() -> dict:
    return json.loads((STATIC / "manifest.json").read_text())


@app.api_route("/play/{name}", methods=["GET", "HEAD"])
def play(name: str, request: Request) -> Response:
    packed = PLAY / f"{name}.gz"
    if name in TYPES and packed.is_file():
        headers = {"Vary": "Accept-Encoding", "Cache-Control": "public, max-age=3600"}
        if "gzip" in request.headers.get("accept-encoding", ""):
            return FileResponse(packed, media_type=TYPES[name], headers={**headers, "Content-Encoding": "gzip"})
        return Response(gzip.decompress(packed.read_bytes()), media_type=TYPES[name], headers=headers)
    path = PLAY / name
    if path.parent != PLAY or not path.is_file():
        raise HTTPException(404)
    return FileResponse(path)


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
