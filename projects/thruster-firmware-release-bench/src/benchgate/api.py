import hashlib
import hmac
import json
import secrets
import shutil
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .access import USERS, AuditLog, check
from .build import TARGETS, Builder
from .pipeline import BOUNDS, CHANGES, DEFAULTS, run_pipeline

STATIC = Path(__file__).parent / "static"
MAX_RUNS = 50
MAX_AUDIT = 1000


class State:
    def __init__(self):
        self.builder = Builder()
        self.key = secrets.token_bytes(32)
        self.runs: list[dict] = []
        self.audit = AuditLog()
        run_pipeline(self.builder, "main")  # warm the cache with main, as a CI server would have

    def close(self):
        shutil.rmtree(self.builder.cache, ignore_errors=True)


class RunRequest(BaseModel):
    user: str
    change: str
    tune: dict[str, float] = {}


class UserRequest(BaseModel):
    user: str


def public(run: dict) -> dict:
    artifacts = {
        name: {"sha256": a["sha256"], "controlled": TARGETS[name]["controlled"]} for name, a in run["artifacts"].items()
    }
    return {**{k: v for k, v in run.items() if k not in ("artifacts", "author_id")}, "artifacts": artifacts}


def create_app() -> FastAPI:
    app = FastAPI(title="Thruster firmware release bench")
    lock = threading.Lock()
    holder = {"state": State()}

    def state() -> State:
        return holder["state"]

    def guard(user, action, detail, controlled=False):
        refusal = check(user, action, controlled)
        if refusal:
            state().audit.add(user, action, False, f"{detail}: {refusal}")
            raise HTTPException(403, refusal)

    def find(run_id: int) -> dict:
        for run in state().runs:
            if run["id"] == run_id:
                return run
        raise HTTPException(404, "No such run. The bench may have been reset.")

    @app.get("/health")
    def health():
        return {"ok": True, "compiler": state().builder.compiler}

    @app.get("/api/meta")
    def meta():
        return {
            "users": {k: {"label": v["label"], "us_person": v["us_person"]} for k, v in USERS.items()},
            "changes": {k: {"title": v["title"], "params": {**DEFAULTS, **v["defines"]}} for k, v in CHANGES.items()},
            "bounds": BOUNDS,
        }

    @app.get("/api/state")
    def snapshot():
        with lock:
            s = state()
            return {"runs": [public(r) for r in reversed(s.runs)], "audit": s.audit.entries[::-1][:40],
                    "audit_intact": s.audit.intact()}

    @app.post("/api/runs")
    def start(body: RunRequest):
        if body.change not in CHANGES or set(body.tune) - set(DEFAULTS):
            raise HTTPException(422, "Unknown change or setting.")
        with lock:
            s = state()
            if len(s.runs) >= MAX_RUNS or len(s.audit.entries) >= MAX_AUDIT:
                s.close()
                s = holder["state"] = State()
            guard(body.user, "run", body.change)
            try:
                result = run_pipeline(s.builder, body.change, body.tune)
            except ValueError as error:
                raise HTTPException(422, str(error)) from error
            run = {**result, "id": len(s.runs) + 1, "author_id": body.user,
                   "author": USERS[body.user]["label"], "release": None}
            s.runs.append(run)
            s.audit.add(body.user, "run", True, f"run {run['id']} {'passed' if run['passed'] else 'failed'}")
            return public(run)

    @app.post("/api/runs/{run_id}/release")
    def release(run_id: int, body: UserRequest):
        with lock:
            s = state()
            run = find(run_id)
            guard(body.user, "approve", f"release run {run_id}")
            refusal = None
            if not run["passed"]:
                refusal = "Blocked: this run has failing checks."
            elif run["author_id"] == body.user:
                refusal = "Two-person rule: the person who started a run cannot approve it."
            if refusal:
                s.audit.add(body.user, "approve", False, f"release run {run_id}: {refusal}")
                raise HTTPException(409, refusal)
            manifest = {
                "run": run_id,
                "change": run["title"],
                "params": run["params"],
                "artifacts": {n: a["sha256"] for n, a in run["artifacts"].items()},
                "approved_by": USERS[body.user]["label"],
            }
            payload = json.dumps(manifest, sort_keys=True).encode()
            run["release"] = {"manifest": manifest, "signature": hmac.new(s.key, payload, hashlib.sha256).hexdigest()}
            s.audit.add(body.user, "approve", True, f"release run {run_id} signed")
            return public(run)

    @app.get("/api/runs/{run_id}/artifacts/{name}")
    def download(run_id: int, name: str, user: str):
        with lock:
            artifact = find(run_id)["artifacts"].get(name)
            if not artifact:
                raise HTTPException(404, "No such artifact.")
            guard(user, "download", f"{name} from run {run_id}", TARGETS[name]["controlled"])
            data = artifact["path"].read_bytes()
            state().audit.add(user, "download", True, f"{name} from run {run_id}")
        return Response(data, media_type="application/octet-stream",
                        headers={"Content-Disposition": f'attachment; filename="{name}.so"'})

    @app.post("/api/reset")
    def reset():
        with lock:
            state().close()
            holder["state"] = State()
        return {"ok": True}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
