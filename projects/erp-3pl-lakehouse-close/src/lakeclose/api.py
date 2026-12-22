import os
import tempfile
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import feeds
from .pipeline import Lake

STATIC = Path(__file__).parent / "static"


class Mapping(BaseModel):
    code: str
    sku: str


def create_app(root=None):
    app = FastAPI(title="ERP and 3PL lakehouse close")
    lake = Lake(root or os.environ.get("LAKE_DIR") or Path(tempfile.gettempdir()) / "lakeclose")
    lock = threading.Lock()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/state")
    def state():
        with lock:
            return lake.state()

    @app.post("/api/load/{batch}")
    def load(batch: str):
        if batch not in feeds.BATCHES:
            raise HTTPException(404, "unknown batch")
        with lock:
            # Every replay appends to bronze on a shared demo; stop it growing without bound.
            if len(lake.batches) >= 20:
                raise HTTPException(409, "load limit reached, press Reset")
            lake.load(batch)
            return lake.state()

    @app.post("/api/map")
    def map_code(m: Mapping):
        with lock:
            try:
                lake.map_code(m.code, m.sku)
            except ValueError as e:
                raise HTTPException(422, str(e)) from e
            return lake.state()

    @app.post("/api/reset")
    def reset():
        with lock:
            lake.reset()
            return lake.state()

    return app
