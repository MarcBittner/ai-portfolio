"""The web app: one page, a few routes, no sign-in and no typed text."""

import os
import re
import secrets
import threading
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import configs, view
from .questions import BY_ID, QUESTIONS
from .registry import Registry

PAGE = Path(__file__).with_name("static") / "index.html"


class Build(BaseModel):
    repair: str


class Ask(BaseModel):
    question_id: str


def create_app(state_dir=None):
    registry = Registry(state_dir or os.environ.get("STATE_DIR", "state"))
    app = FastAPI(title="Manual edition signoff", docs_url=None, redoc_url=None, openapi_url=None)
    jobs, guard = {}, threading.Lock()

    # A run's results never change, so each is read from the artifact store once.
    by_run = lru_cache(maxsize=512)(registry.results)

    @lru_cache(maxsize=512)
    def run_name(run_id):
        return registry.client.get_run(run_id).info.run_name

    def load(version):
        return by_run(version.run_id)

    def visitor(request, response):
        sid = request.cookies.get("visitor", "")
        if not re.fullmatch(r"[0-9a-f]{16}", sid):
            sid = secrets.token_hex(8)
            response.set_cookie("visitor", sid, httponly=True, samesite="lax", max_age=7 * 86400)
        return sid

    def running(sid):
        return sid in jobs and jobs[sid]["running"]

    def state_of(sid):
        return view.state(registry, sid, load, run_name)

    def idle(sid):
        if running(sid):
            raise HTTPException(409, "A build is still running. Wait for its result.")

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/")
    def page():
        return FileResponse(PAGE, headers={"cache-control": "no-cache"})

    @app.get("/api/state")
    def state(request: Request, response: Response):
        return state_of(visitor(request, response))

    @app.post("/api/build", status_code=202)
    def build(body: Build, request: Request, response: Response):
        sid = visitor(request, response)
        if body.repair not in configs.REPAIRS:
            raise HTTPException(422, "Pick a repair from the list.")
        with guard:
            if running(sid):
                return jobs[sid]
            now = view.state(registry, sid, load, run_name)
            if any(r["id"] == body.repair and r["applied"] for r in now["repairs"]):
                raise HTTPException(409, "The last build already has this repair.")
            job = jobs[sid] = {"running": True, "done": 0, "total": len(QUESTIONS), "error": ""}

        def work():
            try:
                registry.build(sid, body.repair, lambda n: job.update(done=n))
            except Exception:
                job["error"] = "The build did not finish. Nothing was released. Press Build and judge again."
                raise
            finally:
                job["running"] = False

        threading.Thread(target=work, daemon=True).start()
        return job

    @app.get("/api/job")
    def job(request: Request, response: Response):
        return jobs.get(visitor(request, response), {"running": False, "done": 0, "total": len(QUESTIONS), "error": ""})

    @app.post("/api/ask")
    def ask(body: Ask, request: Request, response: Response):
        sid = visitor(request, response)
        if body.question_id not in BY_ID:
            raise HTTPException(422, "Pick a question from the list.")
        idle(sid)
        with registry.lock:
            other = view.state(registry, sid, load, run_name)["other"]
            serving, second = registry.ask(sid, body.question_id, other)
        return {"serving": serving, "other": second}

    @app.post("/api/rollback")
    def rollback(request: Request, response: Response):
        sid = visitor(request, response)
        idle(sid)
        try:
            registry.rollback(sid)
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
        return state_of(sid)

    @app.post("/api/reset")
    def reset(request: Request, response: Response):
        sid = visitor(request, response)
        idle(sid)
        registry.forget(sid)
        jobs.pop(sid, None)
        return state_of(sid)

    return app
