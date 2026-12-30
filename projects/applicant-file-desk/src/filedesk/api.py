from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from . import engine, samples

app = FastAPI(title="Applicant file desk", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"
MAX_BYTES = 60_000


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/files")
def files():
    return {"files": samples.FILES, "checks": engine.CHECKS}


async def body(request: Request) -> dict:
    raw = b""
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BYTES:
            raise HTTPException(413, "documents: more than 60,000 characters in one file")
    try:
        import json

        data = json.loads(raw or b"{}")
    except (ValueError, RecursionError):
        raise HTTPException(400, "body: not JSON") from None
    if not isinstance(data, dict):
        raise HTTPException(400, "body: an object is expected")
    return data


@app.post("/api/check")
async def check(request: Request):
    d = await body(request)
    name, docs, rent, accepted = d.get("applicant"), d.get("documents"), d.get("rent", 0), d.get("accepted", {})
    if not isinstance(name, str) or not name.strip():
        raise HTTPException(422, "applicant: enter the applicant's name")
    if not isinstance(docs, list) or not docs or len(docs) > 12 or not all(isinstance(t, str) and t.strip() for t in docs):
        raise HTTPException(422, "documents: 1 to 12 documents with text in each")
    if isinstance(rent, bool) or not isinstance(rent, int | float) or not 0 <= rent <= 1_000_000:
        raise HTTPException(422, "rent: a number from 0 to 1,000,000")
    if not isinstance(accepted, dict) or not all(isinstance(v, str) for v in accepted.values()):
        raise HTTPException(422, "accepted: finding id to reason")
    return engine.check_file(name, docs, rent, accepted)


@app.post("/api/measure")
async def measure(request: Request):
    off = (await body(request)).get("off", [])
    if not isinstance(off, list) or not all(isinstance(x, str) and x in engine.CHECKS for x in off):
        raise HTTPException(422, "off: names of checks")
    from . import evaluate

    return evaluate.run(set(off))
