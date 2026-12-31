import json
import secrets
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from clusterdesk.engine import BACKENDS, Refused, World

app = FastAPI(title="Dedicated cluster desk", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"
LIMIT = 400
worlds: OrderedDict[str, World] = OrderedDict()
lock = threading.Lock()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(PAGE, headers={"Cache-Control": "no-cache"})


def answer(sid, world, status=200, errors=None):
    return JSONResponse({"session": sid, "errors": errors or [], **world.view()}, status, headers={"Cache-Control": "private, no-store"})


def fail(status, field, message):
    return JSONResponse({"errors": [{"field": field, "message": message}]}, status)


@app.post("/api/session")
def session():
    with lock:
        sid = secrets.token_urlsafe(12)
        worlds[sid] = World()
        while len(worlds) > LIMIT:
            worlds.popitem(last=False)
        return answer(sid, worlds[sid])


def apply(w, action, body):
    if action == "create":
        w.admit(body.get("name"), body.get("tenant"), body.get("gpuNodes"), body.get("version"))
    elif action == "delete":
        w.delete(str(body.get("name")))
    elif action == "step":
        w.step()
    elif action == "kill":
        w.kill_leader()
    elif action == "stall":
        w.stall_leader()
    elif action == "fail-node":
        w.fail_node()
    elif action == "rollout":
        w.start_rollout(body.get("version"))
    elif action == "checks":
        w.checks = body.get("on") is not False
        w.say("you", "write checks " + ("on" if w.checks else "OFF"))
    elif action == "backend" and body.get("name") in BACKENDS:
        w.backend = body["name"]
        w.say("you", f"provisioning backend is now {w.backend}; no Cluster object changes")
    else:
        raise Refused([{"field": "action", "message": "unknown action"}])


@app.post("/api/{sid}/{action}")
async def act(sid: str, action: str, request: Request):
    raw = b""
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > 2000:
            return fail(413, "body", "at most 2000 bytes")
    try:
        body = json.loads(raw or b"{}")
        assert isinstance(body, dict)
    except (ValueError, AssertionError, RecursionError):
        return fail(400, "body", "must be a JSON object")
    with lock:
        w = worlds.get(sid)
        if w is None:
            return fail(404, "session", "this session has ended: press Start over")
        worlds.move_to_end(sid)
        try:
            apply(w, action, body)
        except Refused as e:
            return answer(sid, w, 422, e.errors)
        return answer(sid, w)
