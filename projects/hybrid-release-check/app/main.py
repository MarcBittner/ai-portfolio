import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from .check import BadInput, check
from .samples import SAMPLES

LIMIT = 200_000
FIELDS = ("tested", "commit", "argo", "recap", "hosts")
PAGE = Path(__file__).parent / "static" / "index.html"
app = FastAPI(title="Release check", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/samples")
def samples():
    return SAMPLES


def refuse(status, field, message):
    return JSONResponse({"field": field, "error": message}, status_code=status)


@app.post("/api/check")
async def run(request: Request):
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > LIMIT:
            return refuse(413, "argo", "Too much text: 200 KB at most.")
    try:
        data = json.loads(body)
        values = {k: data.get(k, "") for k in FIELDS}
    except (ValueError, AttributeError, RecursionError):
        return refuse(400, "body", "Send a JSON object.")
    for key, value in values.items():
        if not isinstance(value, str):
            return refuse(400, key, f"{key} must be text.")
    try:
        return check(**values)
    except BadInput as e:
        return refuse(400, e.field, e.message)
