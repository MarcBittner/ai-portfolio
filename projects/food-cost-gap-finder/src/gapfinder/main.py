import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import notes

app = FastAPI(title="Food cost gap finder", docs_url=None, redoc_url=None)
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


@app.exception_handler(RequestValidationError)
async def plain_error(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(p) for p in first["loc"] if p != "body")
    return JSONResponse({"detail": f"{where or 'The request'}: {first['msg']}"}, status_code=422)


@app.get("/health")
def health():
    return {"status": "ok", "model": "set" if os.environ.get("LLM_GATEWAY_URL") else "none"}


@app.post("/api/read-notes")
def read_notes(req: notes.Request):
    if len(req.notes) > 200 or len(req.items) > 500 or len(req.stores) > 200:
        raise HTTPException(422, "At most 200 notes, 500 items and 200 stores can be read at once.")
    return notes.read(req)


if (WEB / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
