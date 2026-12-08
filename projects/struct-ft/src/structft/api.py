"""FastAPI app: extraction API, eval results and the UI.

  GET  /health     liveness
  GET  /providers  model routing / availability (never exposes keys)
  GET  /examples   guided sample documents
  POST /extract    document -> validate/repair trace
  GET  /eval       recorded offline before/after results and dataset manifest
  GET  /limits     request caps
"""

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from structft import __version__, evalharness, finetune, llm
from structft.extract import MAX_ROUNDS, MAX_TEXT, extract
from structft.schemas import SCHEMAS

MAX_BODY = 64 * 1024
_STATIC = Path(__file__).parent / "static"


class ExtractRequest(BaseModel):
    kind: str = Field(max_length=16)
    text: str = Field(min_length=1, max_length=MAX_TEXT)
    provider: str | None = Field(default="auto", max_length=32)
    max_rounds: int = Field(default=MAX_ROUNDS, ge=0, le=MAX_ROUNDS)


class _BodyLimit:
    def __init__(self, app, limit: int):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        declared = dict(scope["headers"]).get(b"content-length")
        if declared is None:
            if scope["method"] in ("POST", "PUT", "PATCH"):
                return await self._reject(send, 411, "content-length required")
        elif not declared.isdigit():
            return await self._reject(send, 400, "bad content-length")
        elif int(declared) > self.limit:
            return await self._reject(send, 413, "request body too large")
        await self.app(scope, receive, send)

    async def _reject(self, send, status: int, detail: str):
        body = json.dumps({"detail": detail}).encode()
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"),
                                (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})


def _examples() -> list[dict]:
    docs = finetune.load_eval_docs()
    out: list[dict] = []
    for kind in SCHEMAS:
        d = next(x for x in docs if x["kind"] == kind)
        out.append({"title": f"{kind} document", "kind": kind, "text": d["text"]})
    for d in docs:
        if extract(d["kind"], d["text"], "offline")["repair_rounds"] >= 2:
            out.append({"title": f"{d['kind']} needing 2 repair rounds", "kind": d["kind"],
                        "text": d["text"]})
            break
    return out


def create_app() -> _BodyLimit:
    app = FastAPI(title="struct-ft", version=__version__)
    examples = _examples()

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__, "provider": llm.resolve_order()[0]}

    @app.get("/providers")
    def providers() -> dict:
        return llm.providers_status()

    @app.get("/examples")
    def get_examples() -> dict:
        return {"examples": examples}

    @app.get("/schemas")
    def schemas() -> dict:
        return SCHEMAS

    @app.post("/extract")
    def run(req: ExtractRequest) -> dict:
        if req.kind not in SCHEMAS:
            raise HTTPException(422, f"kind must be one of {sorted(SCHEMAS)}")
        try:
            return extract(req.kind, req.text, req.provider, req.max_rounds)
        except Exception as exc:
            raise HTTPException(502, f"extraction failed: {type(exc).__name__}") from exc

    @app.get("/eval")
    def eval_results() -> dict:
        return {"results": json.loads(evalharness.RESULTS.read_text()),
                "dataset": finetune.load_manifest()}

    @app.get("/limits")
    def limits() -> dict:
        return {"max_text_chars": MAX_TEXT, "max_repair_rounds": MAX_ROUNDS,
                "max_request_bytes": MAX_BODY}

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(_STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=_STATIC), name="static")
    return _BodyLimit(app, MAX_BODY)


app = create_app()
