"""The page and its few routes. Nothing here is private: there is no sign-in."""

import json
import os
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from nodeorder.catalog import FAULTS, NETWORKS, SIZES, STEPS
from nodeorder.stack import Stack

HERE = Path(__file__).parent
MAX_RUNNING = 6
KEEP_SECONDS = 600


class Order(BaseModel):
    model_config = ConfigDict(extra="forbid")
    network: Literal["amber", "birch", "cedar"]
    size: Literal["small", "medium", "large"]
    fault: Literal["answer", "disk", "start", "none"]
    key: bool


def create_app(folder: Path | None = None, **stack_options) -> FastAPI:
    stack = Stack(folder or Path(os.environ.get("DATA_DIR", tempfile.gettempdir() + "/nodeorder")), **stack_options)

    @asynccontextmanager
    async def lifespan(app):
        async with stack:
            yield

    app = FastAPI(title="Half-built node order", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=HERE / "static"))

    @app.middleware("http")
    async def small_bodies_only(request: Request, call_next):
        length = request.headers.get("content-length", "0")
        if not length.isdigit() or int(length) > 1000 or "transfer-encoding" in request.headers:
            return JSONResponse({"detail": "That request is too large."}, status_code=413)
        return await call_next(request)

    @app.get("/")
    def page():
        return FileResponse(HERE / "static" / "index.html")

    @app.get("/health")
    def health():
        return JSONResponse({"ok": stack.healthy()}, status_code=200 if stack.healthy() else 503)

    @app.get("/api/options")
    def options():
        return {"networks": {k: v[0] for k, v in NETWORKS.items()},
                "sizes": {k: {"label": v[0], "price": v[1]} for k, v in SIZES.items()},
                "faults": FAULTS, "steps": [label for _, label in STEPS]}

    @app.get("/api/recorded")
    def recorded():
        data = json.loads((HERE / "recorded.json").read_text())
        data.pop("rows")
        return data

    @app.post("/api/orders", status_code=201)
    async def place(order: Order):
        for old in stack.store.all():
            if time.time() - old["placed"] > KEEP_SECONDS:
                await stack.delete(old["id"])
        if stack.running() >= MAX_RUNNING:
            raise HTTPException(409, "Many orders are being set up right now. Try again in a few seconds.")
        return {"id": await stack.place(order.network, order.size, order.fault, order.key)}

    @app.get("/api/orders/{order_id}")
    async def show(order_id: str):
        view = await stack.view(order_id)
        if view is None:
            raise HTTPException(404, "That order is gone. Place a new one.")
        return view

    @app.delete("/api/orders/{order_id}", status_code=204)
    async def remove(order_id: str):
        if stack.store.get(order_id):
            await stack.delete(order_id)
        return Response(status_code=204)

    return app
