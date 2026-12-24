import asyncio
import os
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from stimconsole import db
from stimconsole.device import Device, Refused

MAX_LIVE = 40
IDLE_SECONDS = 600
TICK = 0.2
live = 0


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init()
    yield


app = FastAPI(title="Brain stimulation session console", lifespan=lifespan)


@app.middleware("http")
async def no_store(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


def workspace(x_workspace: str = Header(default="")) -> str:
    if not x_workspace or not db.exists(x_workspace):
        raise HTTPException(404, "Unknown workspace")
    return x_workspace


@app.get("/health")
def health():
    with db.connect() as con:
        con.execute("select 1")
    return {"ok": True}


@app.post("/api/workspace")
def create():
    return {"id": db.new_workspace()}


@app.post("/api/reset")
def reset(ws: str = Depends(workspace)):
    db.reset(ws)
    return {"ok": True}


@app.get("/api/patients")
def patients(ws: str = Depends(workspace)):
    return db.patients(ws)


@app.get("/api/sync")
def sync(ws: str = Depends(workspace)):
    return db.sync_view(ws)


class Online(BaseModel):
    online: bool


@app.post("/api/sync/online")
def online(body: Online, ws: str = Depends(workspace)):
    db.set_online(ws, body.online)
    return db.sync_view(ws)


@app.post("/api/sync/{record_id}/{action}")
def replay(record_id: uuid.UUID, action: str, ws: str = Depends(workspace)):
    if action not in ("resend", "tamper"):
        raise HTTPException(404, "Unknown action")
    result = db.replay(ws, str(record_id), action == "tamper")
    if result is None:
        raise HTTPException(409, "That record has not been uploaded yet")
    return {"result": result, **db.sync_view(ws)}


def parse_score(value) -> int | None:
    return value if type(value) is int and 0 <= value <= 27 else None


@app.websocket("/ws/session")
async def session(socket: WebSocket, ws: str = "", patient: str = ""):
    global live
    await socket.accept()
    if live >= MAX_LIVE or not await asyncio.to_thread(db.exists, ws) \
            or not await asyncio.to_thread(db.patients, ws, patient):
        await socket.close(code=4001 if live < MAX_LIVE else 4002)
        return
    live += 1
    device, phq9, saved = Device(), None, False
    inbox: asyncio.Queue = asyncio.Queue(maxsize=50)

    async def receive():
        try:
            while True:
                message = await socket.receive_json()
                if isinstance(message, dict):
                    await inbox.put(message)
        except (WebSocketDisconnect, ValueError, KeyError, RuntimeError):
            await inbox.put(None)

    async def save():
        nonlocal saved
        if saved or device.pulses <= 0:
            return
        saved = True
        record = {"patient": patient, "phq9": phq9, **device.record()}
        await asyncio.to_thread(db.queue, ws, record)
        device.log("Session record sealed for upload")

    reader = asyncio.create_task(receive())
    last = touched = time.monotonic()
    try:
        while True:
            error = ""
            try:
                message = await asyncio.wait_for(inbox.get(), TICK)
                if message is None:
                    break
                touched = time.monotonic()
                command = str(message.get("command", ""))
                if command == "new":
                    await save()
                    device, phq9, saved = Device(), None, False
                else:
                    if command == "start":
                        phq9 = parse_score(message.get("phq9"))
                    device.command(command)
            except TimeoutError:
                pass
            except Refused as refused:
                error = str(refused)
            now = time.monotonic()
            device.tick(min(now - last, 1.0))
            last = now
            if device.state in ("completed", "stopped"):
                await save()
            if now - touched > IDLE_SECONDS and device.state != "running":
                await socket.close(code=4003)
                break
            await socket.send_json({**device.snapshot(), "error": error, "saved": saved})
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        live -= 1
        reader.cancel()
        if device.state in ("running", "paused"):
            device.state = "stopped"
        await save()


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
