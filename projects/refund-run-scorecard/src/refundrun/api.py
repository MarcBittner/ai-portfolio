"""The page and its five calls. Each visitor has a folder of their own, and a run is a process of its own."""

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import harness, model, score, store
from .checks import SOP
from .data import REQUESTS

MAX_WORKERS = 3
MAX_VISITORS = 200
MAX_RUNS = 12
COOKIE = "visitor"


class RunRequest(BaseModel):
    context: Literal["needed", "everything", "no_rules"]
    criteria: list[Literal["amount", "limit", "reason"]]


def create_app(data: Path | None = None, web: Path | None = None) -> FastAPI:
    data = data or Path(os.environ.get("DATA_DIR") or tempfile.gettempdir()) / "refundrun"
    data.mkdir(parents=True, exist_ok=True)
    web = web or Path(os.environ.get("WEB_DIST") or Path(__file__).parents[2] / "web" / "dist")
    app = FastAPI(title="Refund run scorecard", docs_url=None, redoc_url=None, openapi_url=None)
    workers: dict[str, subprocess.Popen] = {}
    lock = threading.Lock()
    baseline = (json.loads(model.FILE.read_text()).get("baseline") or {}).get("input_tokens")

    def visitor(request: Request, response: Response) -> tuple[str, Path]:
        sid = request.cookies.get(COOKIE, "")
        if not re.fullmatch(r"[0-9a-f]{32}", sid):
            sid = secrets.token_hex(16)
            response.set_cookie(COOKIE, sid, httponly=True, samesite="lax")
        return sid, data / sid

    def alive(sid: str) -> bool:
        proc = workers.get(sid)
        if proc and proc.poll() is None:
            return True
        workers.pop(sid, None)
        return False

    def last_run(folder: Path) -> int:
        if not (folder / "run.db").exists():
            return 0
        con = store.run_db(folder)
        row = con.execute("SELECT max(run_id) FROM runs").fetchone()
        con.close()
        return row[0] or 0

    def start(sid: str, folder: Path, run_id: int) -> None:
        if sum(alive(s) for s in list(workers)) >= MAX_WORKERS:
            raise HTTPException(409, "Other visitors' runs are going. Try again in a few seconds.")
        workers[sid] = subprocess.Popen([sys.executable, "-m", "refundrun.worker", str(folder), str(run_id)],
                                        env=os.environ | {"PYTHONPATH": str(Path(__file__).parents[1])})

    def kill(sid: str) -> bool:
        if not alive(sid):
            return False
        proc = workers.pop(sid)
        proc.kill()
        proc.wait()
        return True

    def make_room() -> None:
        folders = sorted((p for p in data.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime)
        for folder in folders[: max(0, len(folders) - MAX_VISITORS + 1)]:
            if not alive(folder.name):
                shutil.rmtree(folder, ignore_errors=True)

    def state(sid: str, folder: Path) -> dict:
        # Asked first: a run that ends while the database is read is reported on the next call.
        running = alive(sid)
        newest = last_run(folder)
        current = score.result(folder, newest) if newest else None
        if current:
            done = current["state"] == "finished"
            current["status"] = "finished" if done else "running" if running else "stopped"
        history = []
        for run_id in range(newest, 0, -1):
            past = current if run_id == newest else score.result(folder, run_id)
            if past["state"] == "finished":
                history.append({k: past[k] for k in (
                    "run", "context", "criteria", "right", "total", "cost_usd", "failed_checks", "stops")})
        return {"run": current, "history": history}

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/api/setup")
    def setup():
        return {"rules": [line for line in SOP.splitlines() if line[:1].isdigit()], "cli_tokens": baseline,
                "requests": [{"number": n, "message": m} for n, _c, m in REQUESTS]}

    @app.get("/api/state")
    def get_state(request: Request, response: Response):
        sid, folder = visitor(request, response)
        with lock:
            return state(sid, folder)

    @app.post("/api/run")
    def run(body: RunRequest, request: Request, response: Response):
        sid, folder = visitor(request, response)
        with lock:
            if alive(sid):
                con = store.run_db(folder)
                done = con.execute("SELECT state FROM runs WHERE run_id = ?", (last_run(folder),)).fetchone()[0]
                con.close()
                if done != "finished":
                    raise HTTPException(409, "A run is already going.")
                # Its last write is in, and the process is only closing.
                workers.pop(sid).wait()
            if last_run(folder) >= MAX_RUNS:
                raise HTTPException(409, "That is as many runs as are kept. Press Reset sample data to go on.")
            if not folder.exists():
                make_room()
                folder.mkdir(parents=True)
            start(sid, folder, harness.new_run(folder, body.context, body.criteria))
            return state(sid, folder)

    @app.post("/api/stop")
    def stop(request: Request, response: Response):
        sid, folder = visitor(request, response)
        with lock:
            if not kill(sid):
                raise HTTPException(409, "No run is going.")
            con = store.run_db(folder)
            with con:
                con.execute("UPDATE runs SET stops = stops + 1 WHERE run_id = ? AND state != 'finished'",
                            (last_run(folder),))
            con.close()
            return state(sid, folder)

    @app.post("/api/resume")
    def resume(request: Request, response: Response):
        sid, folder = visitor(request, response)
        with lock:
            current = state(sid, folder)["run"]
            if not current or current["status"] != "stopped":
                raise HTTPException(409, "There is no stopped run to resume.")
            start(sid, folder, current["run"])
            return state(sid, folder)

    @app.post("/api/reset")
    def reset(request: Request, response: Response):
        sid, folder = visitor(request, response)
        with lock:
            kill(sid)
            shutil.rmtree(folder, ignore_errors=True)
            return state(sid, folder)

    if web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    return app
