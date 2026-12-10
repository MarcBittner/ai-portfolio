import hashlib
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from change_evals import compare, harness, llm
from change_evals.changes import BASE, CHANGES
from change_evals.tasks import BY_ID, RULES

app = FastAPI(title="coding-agent-change-evals")
INDEX = Path(__file__).parent / "static" / "index.html"


def _change(key: str) -> dict:
    if key not in CHANGES:
        raise HTTPException(404, "unknown change")
    return CHANGES[key]


def _task(task_id: str):
    if task_id not in BY_ID:
        raise HTTPException(404, "unknown task")
    return BY_ID[task_id]


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"status": "ok", "model_gateway": bool(llm.GATEWAY)}


@app.get("/api/changes")
def changes():
    return {
        "base": BASE.as_dict(),
        "rules": {k: {"title": v[0], "tokens": v[1], "text": v[2]} for k, v in RULES.items()},
        "changes": [{"key": k, "title": c["title"], "pitch": c["pitch"], "trials": c["trials"],
                     "setup": c["setup"].as_dict()} for k, c in CHANGES.items()],
    }


@app.get("/api/compare/{key}")
def run_compare(key: str):
    c = _change(key)
    return compare.compare(BASE, c["setup"], c["trials"])


@app.get("/api/trace/{key}/{task_id}")
def trace(key: str, task_id: str, seed: int = 0):
    c, task = _change(key), _task(task_id)
    if not 0 <= seed < 10_000:
        raise HTTPException(422, "seed out of range")
    return {"task": {"id": task.id, "title": task.title, "signature": task.signature},
            "before": harness.run(task, BASE, seed), "after": harness.run(task, c["setup"], seed)}


@app.get("/api/gate-check")
def gate_check():
    return compare.gate_check(BASE)


@app.post("/api/live/{task_id}")
def live(task_id: str, request: Request):
    task = _task(task_id)
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    visitor = hashlib.sha256(ip.encode()).hexdigest()[:16]
    try:
        return {"available": True, **llm.try_task(task, visitor)}
    except llm.GatewayUnavailable as e:
        return {"available": False, "reason": str(e)}
