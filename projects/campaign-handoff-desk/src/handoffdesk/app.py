import copy
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse

from . import analysis, data

app = FastAPI(title="Campaign handoff desk")
STATIC = Path(__file__).parent / "static"
ROWS = data.history()
MAX_BYTES = 1_000_000

_lock = threading.Lock()
_subs = data.submissions()


def _find(sub_id: str) -> dict:
    for sub in _subs:
        if sub["id"] == sub_id:
            return sub
    raise HTTPException(404, "No such submission")


def _view(sub: dict) -> dict:
    out = copy.deepcopy(sub)
    out["failed"] = [{"key": k, "label": data.CHECKS[k][0]} for k, ok in sub["checks"].items() if not ok]
    return out


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/findings")
def get_findings():
    return analysis.findings(ROWS)


@app.get("/api/export.csv", response_class=PlainTextResponse)
def export():
    return analysis.to_csv(ROWS)


@app.post("/api/analyze")
async def analyze(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BYTES:
            raise HTTPException(413, "File is larger than 1 MB")
    try:
        return analysis.findings(analysis.parse_csv(body.decode("utf-8")))
    except UnicodeDecodeError:
        raise HTTPException(422, "Not a UTF-8 text file") from None
    except analysis.BadExport as exc:
        raise HTTPException(422, str(exc)) from None


@app.get("/api/workload")
def get_workload():
    return analysis.workload(data.PEOPLE, data.NEXT_WEEK)


@app.get("/api/preflight")
def get_preflight():
    with _lock:
        subs = [_view(s) for s in _subs]
    return {"effect": analysis.preflight_effect(ROWS), "submissions": subs}


@app.post("/api/submissions/{sub_id}/fix/{check}")
def fix(sub_id: str, check: str):
    if check not in data.CHECKS:
        raise HTTPException(404, "No such check")
    with _lock:
        sub = _find(sub_id)
        sub["checks"][check] = True
        return _view(sub)


@app.post("/api/submissions/{sub_id}/send")
def send(sub_id: str):
    with _lock:
        sub = _find(sub_id)
        if not all(sub["checks"].values()):
            raise HTTPException(409, "Pre-flight has not passed")
        sub["sent"] = True
        return _view(sub)


@app.post("/api/reset")
def reset():
    with _lock:
        _subs[:] = data.submissions()
    return {"status": "reset"}


@app.get("/api/sop.md", response_class=PlainTextResponse)
def get_sop():
    return analysis.sop(analysis.preflight_effect(ROWS))
