import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import context, engine, llm, templates
from .data import CASES, LABELS

app = FastAPI(title="launch-readiness-prompt-bench")
STATIC = Path(__file__).parent / "static"
CASE = {c["id"]: c for c in CASES}
_cache: dict[tuple, dict] = {}
_sessions: dict[str, list[tuple[str, str]]] = {}
_lock = threading.Lock()
MAX_SESSIONS = 200


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    return {
        "labels": LABELS,
        "variants": templates.VARIANTS,
        "cases": [{"id": c["id"], "title": c["title"], "note": c["note"], "gold": c["gold"]} for c in CASES],
        "gateway": bool(llm.gateway_url()),
    }


class RunIn(BaseModel):
    variant: str
    case_id: str
    guards: bool = True


@app.post("/api/run")
def run(body: RunIn, request: Request):
    if body.variant not in templates.VARIANTS or body.case_id not in CASE:
        raise HTTPException(404, "unknown variant or case")
    key = (body.variant, body.case_id, body.guards)
    with _lock:
        hit = _cache.get(key)
    if hit and hit["live"]:
        return {**hit, "cached": True}
    case = CASE[body.case_id]
    out = engine.run(body.variant, case["note"], body.guards, _visitor(request))
    out["gold"] = case["gold"]
    out["correct"] = out["label"] == case["gold"]
    out["case_id"] = case["id"]
    with _lock:
        _cache[key] = out
    return {**out, "cached": False}


class NoteIn(BaseModel):
    note: str = Field(min_length=3, max_length=600)
    variant: str = "chain"
    guards: bool = True


@app.post("/api/try")
def try_note(body: NoteIn, request: Request):
    if body.variant not in templates.VARIANTS:
        raise HTTPException(404, "unknown variant")
    return engine.run(body.variant, body.note, body.guards, _visitor(request))


class ChatIn(BaseModel):
    session: str = Field(min_length=4, max_length=40)
    message: str = Field(min_length=1, max_length=400)
    budget: int = Field(default=120, ge=40, le=600)


@app.post("/api/chat")
def chat(body: ChatIn, request: Request):
    with _lock:
        if body.session not in _sessions and len(_sessions) >= MAX_SESSIONS:
            _sessions.pop(next(iter(_sessions)))
        turns = _sessions.setdefault(body.session, [])
        snapshot = list(turns)
    view = context.window(snapshot, body.budget, reserve=context.tokens(body.message) + 30)
    system, prompt = templates.coach_prompt(view["memory"], view["kept"], body.message)
    res = engine.ask(system, prompt, 70, _visitor(request), lambda p: "Offline stand-in: I cannot advise without a model, but the notes above show what you told me.")
    with _lock:
        turns.append(("manager", body.message))
        turns.append(("coach", res["text"]))
        del turns[:-60]
        total = len(turns)
    return {"reply": res["text"], "source": res["source"], "live": res["live"], "ms": res["ms"], "window": {**view, "kept": view["kept"], "dropped": view["dropped"]}, "turns": total}


@app.delete("/api/chat/{session}")
def reset(session: str):
    with _lock:
        _sessions.pop(session, None)
    return {"ok": True}


if STATIC.is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")
