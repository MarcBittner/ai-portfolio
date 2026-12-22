import json
import os
import shutil
from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .feeds import DELIVERIES
from .pipeline import Busy, Warehouse

STATIC = Path(__file__).parent / "static"


class LoadRequest(BaseModel):
    delivery: str
    hold: bool = False


def _plain(value):
    return json.loads(json.dumps(value, default=lambda v: float(v) if isinstance(v, Decimal) else str(v)))


def create_app(home: Path | None = None) -> FastAPI:
    home = Path(home or os.environ.get("WAREHOUSE_HOME", "/tmp/catwarehouse"))
    seed = Path(os.environ.get("WAREHOUSE_SEED", "/nonexistent"))

    def restore() -> bool:
        if not (seed / "published.duckdb").exists():
            return False
        shutil.rmtree(home, ignore_errors=True)
        shutil.copytree(seed, home)
        return True

    @asynccontextmanager
    async def lifespan(app):
        if not restore():
            app.state.warehouse.reset()
        yield

    app = FastAPI(title="Catastrophe exposure warehouse", lifespan=lifespan)
    app.state.warehouse = Warehouse(home)

    def view() -> dict:
        wh = app.state.warehouse
        return _plain({"deliveries": DELIVERIES, **wh.state(), "report": wh.report()})

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/api/state")
    def state():
        with app.state.warehouse.lock:
            return view()

    @app.post("/api/load")
    def load(request: LoadRequest):
        try:
            app.state.warehouse.load(request.delivery, request.hold)
        except KeyError:
            raise HTTPException(404, "unknown delivery") from None
        except Busy as busy:
            raise HTTPException(409, str(busy)) from None
        return state()

    @app.post("/api/reset")
    def reset():
        wh = app.state.warehouse
        if not wh.lock.acquire(blocking=False):
            raise HTTPException(409, "a load is already running")
        try:
            restored = restore()
        finally:
            wh.lock.release()
        if not restored:
            wh.reset()
        return state()

    @app.get("/api/lineage")
    def lineage():
        return app.state.warehouse.lineage()

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    return app


app = create_app()
