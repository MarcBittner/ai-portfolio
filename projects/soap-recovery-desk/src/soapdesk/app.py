import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response

from .desk import Desk

STATIC = Path(__file__).parent / "static"
lock = threading.RLock()
desk: Desk | None = None


@asynccontextmanager
async def lifespan(app):
    global desk
    desk = Desk()
    yield


app = FastAPI(title="SOAP recovery desk", lifespan=lifespan)

ACTIONS = {
    "new-certificate": lambda d, a: d.new_certificate(),
    "import-certificate": lambda d, a: d.import_certificate(),
    "switch-signing": lambda d, a: d.switch_signing(),
    "back-up": lambda d, a: d.back_up(),
    "fix-backup-job": lambda d, a: d.fix_backup_job(),
    "damage-backup": lambda d, a: d.damage_backup(),
    "test-restore": lambda d, a: d.test_restore(),
    "remediate": lambda d, a: d.remediate(a),
    "collect": lambda d, a: d.collect(a),
    "compare": lambda d, a: d.compare(),
    "fix-mapping": lambda d, a: d.fix_mapping(),
    "cut-over": lambda d, a: d.cut(),
    "send": lambda d, a: d.send(a or "none"),
}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    with lock:
        return desk.state()


@app.post("/api/reset")
def reset():
    global desk
    with lock:
        desk = Desk()
        return desk.state()


@app.post("/api/handover")
def handover(request: Request):
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    with lock:
        try:
            return desk.handover(visitor)
        except ValueError as e:
            raise HTTPException(409, str(e)) from e


@app.post("/api/do/{action}")
def do(action: str, arg: str = ""):
    if action not in ACTIONS:
        raise HTTPException(404, "Unknown action.")
    with lock:
        try:
            ACTIONS[action](desk, arg)
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
        except KeyError as e:
            raise HTTPException(404, "Unknown item.") from e
        return desk.state()


@app.post("/soap/eligibility")
async def soap(request: Request):
    body = await request.body()
    if len(body) > 20000:
        raise HTTPException(413, "Message too large.")
    with lock:
        status, reply, _, _ = desk.handle(body)
    return Response(reply, status_code=status, media_type="text/xml")
