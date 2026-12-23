import os
import threading
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .shop import SIZES, Drop, Settings, rows_needed

STATIC = Path(__file__).parent / "static"


class RunRequest(BaseModel):
    shoppers: int = Field(150, ge=20, le=300)
    repeat_percent: int = Field(20, ge=0, le=50)
    idempotent: bool = True
    failing_size: str = ""


def create_app(backend=None) -> FastAPI:
    app = FastAPI(title="Drop day checkout")
    lock = threading.Lock()
    box: dict = {"drop": Drop(backend) if backend else None}

    def connect():
        if os.environ.get("BACKEND") != "gcp":
            from .memory import MemoryBackend

            box["drop"] = Drop(MemoryBackend())
            return
        from .gcp import GcpBackend

        while True:
            try:
                box["drop"] = Drop(GcpBackend())
                return
            except Exception as ex:  # noqa: BLE001 the emulators take a while to listen
                print(f"waiting for Spanner and Pub/Sub: {type(ex).__name__}: {ex}", flush=True)
                time.sleep(3)

    if backend is None:
        threading.Thread(target=connect, daemon=True).start()

    def drop() -> Drop:
        if box["drop"] is None:
            raise HTTPException(503, "Spanner and Pub/Sub are still starting. Try again in a few seconds.")
        return box["drop"]

    def locked(action):
        d = drop()
        if not lock.acquire(timeout=90):
            raise HTTPException(409, "Another visitor's drop is still running.")
        try:
            return {**action(d), "backend": d.backend.name}
        finally:
            lock.release()

    @app.get("/health")
    def health():
        return {"ok": True, "backend_ready": box["drop"] is not None}

    @app.get("/api/state")
    def state():
        return locked(lambda d: d.state())

    @app.post("/api/run")
    def run(req: RunRequest):
        if req.failing_size and req.failing_size not in SIZES:
            raise HTTPException(422, "Unknown size")
        return locked(lambda d: d.run(Settings(**req.model_dump())))

    @app.post("/api/replay")
    def replay():
        return locked(lambda d: d.replay())

    @app.get("/api/rows")
    def rows(orders_per_second: int = 2000, commit_ms: float = 10):
        if not (1 <= orders_per_second <= 1_000_000 and 1 <= commit_ms <= 1000):
            raise HTTPException(422, "Out of range")
        return rows_needed(orders_per_second, commit_ms)

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    return app


app = create_app()
