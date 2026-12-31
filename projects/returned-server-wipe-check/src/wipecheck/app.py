"""The web app. Each visitor has a folder of their own inside one throwaway folder."""

import json
import os
import re
import secrets
import shutil
import tempfile
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from wipecheck import disks, run

MAX_VISITORS = 10
PAGE = Path(__file__).with_name("static") / "index.html"
SERVER = Field(max_length=2, pattern="^s[123]$")


class RunIn(BaseModel):
    server: str = SERVER
    read_back: bool


class ReplaceIn(BaseModel):
    server: str = SERVER


def create_app(root: Path | None = None, keep: bool = False) -> FastAPI:
    root = Path(root or Path(tempfile.gettempdir()) / "wipecheck")
    if not keep:
        shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True, exist_ok=True)
    app = FastAPI(title="Returned server wipe check", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.root = root
    # Steps take milliseconds, so one lock is enough and keeps eviction from racing a run.
    lock = threading.Lock()

    def folder_of(request: Request) -> Path | None:
        sid = request.cookies.get("sid", "")
        return root / sid if re.fullmatch("[0-9a-f]{32}", sid) else None

    def load(folder: Path | None) -> dict:
        try:
            return json.loads((folder / "session.json").read_text())
        except (TypeError, FileNotFoundError):
            return {"replaced": [], "run": None}

    def save(folder: Path, session: dict) -> None:
        temporary = folder / "session.tmp"
        temporary.write_text(json.dumps(session))
        temporary.replace(folder / "session.json")

    def open_folder(request: Request, response: Response) -> Path:
        folder = folder_of(request)
        if folder is None or not folder.is_dir():
            others = sorted(root.iterdir(), key=lambda p: p.stat().st_mtime_ns)
            for old in others[: max(0, len(others) - MAX_VISITORS + 1)]:
                shutil.rmtree(old, ignore_errors=True)
            sid = secrets.token_hex(16)
            response.set_cookie("sid", sid, httponly=True, samesite="lax")
            folder = root / sid
            folder.mkdir()
        return folder

    def view(session: dict) -> dict:
        servers = [
            {
                "id": key, "name": s["name"], "customer": s["customer"], "worn": s["worn"],
                "replaced": key in session["replaced"], "disks": disks.record(key, key in session["replaced"]),
            }
            for key, s in disks.SERVERS.items()
        ]
        return {"servers": servers, "run": session["run"], "bad_blocks": len(disks.WORN_BLOCKS),
                "blocks": disks.BLOCKS, "block_bytes": disks.BLOCK}

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/")
    def page():
        return FileResponse(PAGE)

    @app.get("/api/state")
    def state(request: Request):
        with lock:
            return view(load(folder_of(request)))

    @app.post("/api/run")
    def start(body: RunIn, request: Request, response: Response):
        with lock:
            folder = open_folder(request, response)
            session = load(folder)
            shutil.rmtree(folder / body.server, ignore_errors=True)
            replaced = body.server in session["replaced"]
            session["run"] = run.new(folder / body.server, body.server, body.read_back, replaced)
            save(folder, session)
            return view(session)

    @app.post("/api/run/step")
    def step(request: Request):
        with lock:
            folder = folder_of(request)
            session = load(folder)
            current = session["run"]
            if current is None:
                raise HTTPException(409, "No run has been started. Press Clean this server.")
            if current["done"]:
                raise HTTPException(409, "This run is finished. Press Clean this server to start a new one.")
            run.advance(current, folder / current["server"])
            save(folder, session)
            return view(session)

    @app.post("/api/replace")
    def replace(body: ReplaceIn, request: Request, response: Response):
        if disks.SERVERS[body.server]["worn"] is None:
            raise HTTPException(409, "This server has no worn disk to replace.")
        with lock:
            folder = open_folder(request, response)
            session = load(folder)
            if body.server in session["replaced"]:
                raise HTTPException(409, "The disk has already been replaced.")
            session["replaced"].append(body.server)
            session["run"] = None
            save(folder, session)
            return view(session)

    @app.post("/api/reset")
    def reset(request: Request, response: Response):
        with lock:
            folder = folder_of(request)
            if folder is not None:
                shutil.rmtree(folder, ignore_errors=True)
            response.delete_cookie("sid")
            return view(load(None))

    return app


def main() -> None:
    import uvicorn

    uvicorn.run(create_app(), host="0.0.0.0", port=int(os.environ.get("PORT") or 8080))
