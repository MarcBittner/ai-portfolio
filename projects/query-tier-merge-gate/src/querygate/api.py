import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse

from . import gate
from .samples import SAMPLES, build

HERE = Path(__file__).parent
MAX_BODY = 200_000
app = FastAPI(title="Query tier merge gate", docs_url=None, redoc_url=None)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/samples")
def samples() -> dict:
    return {key: {"title": s["title"], "note": s["note"], "plan": build(**s["args"])} for key, s in SAMPLES.items()}


@app.post("/api/check")
async def check(request: Request, peak: float = Query(60, ge=1, le=5000), seconds: float = Query(1.5, ge=0.05, le=60), db_limit: int = Query(400, ge=10, le=10000)) -> dict:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY:
            raise HTTPException(413, "plan too large for this demo (200 KB at most)")
    try:
        result = gate.review(json.loads(bytes(body)), peak, seconds, db_limit)
    except gate.BadPlan as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, "plan: not valid JSON") from exc
    return {**result, "comment": gate.comment(result)}
