import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

from .desk import Desk, Refused

STATIC = Path(__file__).parent / "static"


def create_app(state: Path | None = None) -> FastAPI:
    desk = Desk(state or Path(os.environ.get("STATE_DIR", "state")))
    app = FastAPI(title="Model promotion desk")

    @app.exception_handler(Refused)
    def refused(_, exc: Refused):
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/desk")
    def view():
        return desk.view()

    def act(fn, *args):
        with desk.lock:
            fn(*args)
            return desk.view()

    @app.post("/api/next-week")
    def next_week():
        return act(desk.next_week)

    @app.post("/api/train/{recipe}")
    def train(recipe: str):
        return act(desk.train, recipe)

    @app.post("/api/gates")
    def gates():
        return act(desk.run_gates)

    @app.post("/api/promote")
    def promote():
        return act(desk.promote)

    @app.post("/api/rollback")
    def rollback():
        return act(desk.rollback)

    @app.post("/api/reset")
    def reset():
        return act(desk.reset)

    return app
