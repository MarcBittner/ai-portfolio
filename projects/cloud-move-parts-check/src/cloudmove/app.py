import secrets
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .cluster import HAND_CHANGES, Cluster
from .parts import Catalog
from .table import CHOICES, DEFAULTS, PARTS

STATIC = Path(__file__).parent / "static"
MAX_VISITORS = 40
MAX_BODY = 2000


class Choose(BaseModel):
    part: Literal["database", "queue", "signin", "access"]
    option: str


class Change(BaseModel):
    kind: Literal["replicas", "image", "access"]


class Visitor:
    def __init__(self):
        self.choice = dict(DEFAULTS)
        self.cluster: Cluster | None = None
        self.lock = threading.Lock()

    def close(self):
        with self.lock:
            if self.cluster:
                self.cluster.close()
                self.cluster = None


def create_app() -> FastAPI:
    catalog = Catalog.load()
    app = FastAPI(title="Cloud move parts check", docs_url=None, redoc_url=None, openapi_url=None)
    visitors: OrderedDict[str, Visitor] = OrderedDict()
    guard = threading.Lock()

    @app.middleware("http")
    async def limits(request: Request, call_next):
        length = request.headers.get("content-length", "0")
        chunked = "transfer-encoding" in request.headers
        if request.method == "POST" and (chunked or not length.isdigit() or int(length) > MAX_BODY):
            return JSONResponse({"detail": "That request is too long."}, status_code=413)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:"
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def known(request: Request) -> Visitor:
        """The visitor's own state; someone who has changed nothing is not stored."""
        with guard:
            return visitors.get(request.cookies.get("visitor", "")) or Visitor()

    def keep(request: Request, response: Response) -> Visitor:
        dropped = []
        with guard:
            token = request.cookies.get("visitor", "")
            if token not in visitors:
                token = secrets.token_urlsafe(16)
                visitors[token] = Visitor()
                while len(visitors) > MAX_VISITORS:
                    dropped.append(visitors.popitem(last=False)[1])
                response.set_cookie("visitor", token, httponly=True, samesite="lax")
            visitors.move_to_end(token)
            visitor = visitors[token]
        for old in dropped:
            old.close()
        return visitor

    def state(visitor: Visitor) -> dict:
        view = catalog.compare(visitor.choice)
        cluster = visitor.cluster
        view["choice"] = visitor.choice
        view["choices"] = {part: {"var": var, "options": [{"id": i, "label": label} for i, label in options]}
                           for part, (var, options) in CHOICES.items()}
        view["versions"] = catalog.versions
        view["changes"] = HAND_CHANGES
        view["cluster"] = {
            "objects": cluster.view() if cluster else [],
            "commit": cluster.commit if cluster else "",
            "commit_diff": cluster.commit_diff if cluster else "",
            "stale": bool(cluster and cluster.rolled and cluster.rolled != visitor.choice),
            "drift": cluster.drift if cluster else None,
        }
        return view

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/api/state")
    def get_state(request: Request):
        return state(known(request))

    @app.get("/api/part/{part}")
    def get_part(part: str, request: Request):
        if part not in [p[0] for p in PARTS]:
            raise HTTPException(404, "No such part.")
        return catalog.detail(known(request).choice, part)

    @app.post("/api/choose")
    def choose(body: Choose, request: Request, response: Response):
        var, options = CHOICES[body.part]
        if body.option not in [i for i, _ in options]:
            raise HTTPException(422, "That is not one of the choices.")
        visitor = keep(request, response)
        with visitor.lock:
            visitor.choice = {**visitor.choice, var: body.option}
            if visitor.cluster:
                visitor.cluster.drift = None
            return state(visitor)

    @app.post("/api/rollout")
    def rollout(request: Request, response: Response):
        visitor = keep(request, response)
        with visitor.lock:
            if catalog.compare(visitor.choice)["refusals"]:
                raise HTTPException(409, "A part is refused. Choose its replacement, then roll out.")
            visitor.cluster = visitor.cluster or Cluster(catalog.root)
            visitor.cluster.rollout(visitor.choice)
            return state(visitor)

    @app.post("/api/change")
    def change(body: Change, request: Request):
        visitor = known(request)
        with visitor.lock:
            if not (visitor.cluster and visitor.cluster.record):
                raise HTTPException(409, "Nothing is running yet. Press Roll it out first.")
            visitor.cluster.change_by_hand(body.kind)
            return state(visitor)

    @app.post("/api/reset")
    def reset(request: Request, response: Response):
        with guard:
            visitor = visitors.pop(request.cookies.get("visitor", ""), None)
        if visitor:
            visitor.close()
        response.delete_cookie("visitor")
        return state(Visitor())

    @app.get("/flux-run", response_class=PlainTextResponse)
    def flux_run():
        recording = catalog.root / "docs" / "flux-run.txt"
        if not recording.exists():
            raise HTTPException(404, "No recording in this build.")
        return recording.read_text()

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
