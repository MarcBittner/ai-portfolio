"""No state is kept: the browser holds the form, so visitors never see each other's changes."""

import json
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import form, rules, samples, service

HERE = Path(__file__).parent
BODY_MOST = 4000
app = FastAPI(title="Run permit check", docs_url=None, redoc_url=None, openapi_url=None)


@lru_cache(maxsize=1)
def score() -> dict:
    """The forty made-up requests against the answers written for them before the rules."""
    data = json.loads((HERE / "cases.json").read_text())
    right = sum(
        [r["rule"] for r in rules.check(form.read({**data["base"], **c["change"]}))] == c["broken"]
        for c in data["cases"]
    )
    return {"right": right, "of": len(data["cases"])}


@app.get("/health")
def health():
    return {"status": "ok", "generator": bool(service.quadlet_path())}


@app.get("/api/start")
def start():
    return {
        "samples": samples.SAMPLES,
        "fields": {k: {"label": v[0], "longest": v[1]} for k, v in form.FIELDS.items()},
        "rules": [{"id": k, "title": t, "says": s} for k, (t, s) in rules.RULES.items()],
        "score": score(),
    }


def answer_for(req: form.Request) -> dict:
    refusals = rules.check(req)
    answer = {"passed": False, "refusals": refusals, "generator_error": None,
              "file": None, "unit": None, "playbook": None}
    if refusals:
        return answer
    text = service.container_file(req)
    unit, error = service.generate(req.name, text)
    if error:
        return {**answer, "generator_error": error}
    return {**answer, "passed": True, "file": text, "unit": unit, "playbook": service.playbook(req)}


@app.post("/api/check")
async def check(request: Request):
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > BODY_MOST:
            return JSONResponse({"field": "form", "message": "The form is too long."}, 413)
    try:
        req = form.read(json.loads(body))
    except form.FormError as e:
        return JSONResponse({"field": e.field, "message": e.message}, 422)
    except (ValueError, RecursionError):
        return JSONResponse({"field": "form", "message": "The form could not be read."}, 422)
    return answer_for(req)


@app.get("/")
def page():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
