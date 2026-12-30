from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse

from . import gate

HERE = Path(__file__).parent
MAX_BODY = 20_000
app = FastAPI(title="Connector release canary", docs_url=None, redoc_url=None)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/releases")
def releases() -> dict:
    return {k: {"title": r["title"], "note": r["note"]} for k, r in gate.RELEASES.items()}


@app.get("/api/replay")
def replay(release: str, share: int = Query(5, ge=1, le=50), margin: float = Query(2, ge=0.1, le=50), min_calls: int = Query(50, ge=1, le=100000)) -> dict:
    if release not in gate.RELEASES:
        raise HTTPException(422, "release: unknown")
    return gate.replay(release, share, margin / 100, min_calls)


@app.post("/api/judge")
async def judge(request: Request, margin: float = Query(2, ge=0.1, le=50), min_calls: int = Query(50, ge=1, le=100000)) -> dict:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY:
            raise HTTPException(413, "too much text for this demo (20 KB at most)")
    try:
        result = gate.judge(gate.parse(body.decode("utf-8")), margin / 100, min_calls)
    except gate.BadInput as exc:
        raise HTTPException(422, str(exc)) from exc
    except UnicodeDecodeError as exc:
        raise HTTPException(422, "text: not readable as UTF-8") from exc
    return {**result, "note": gate.note(result, None, None), "flags": gate.flags(result)}
