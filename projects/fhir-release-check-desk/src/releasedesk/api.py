import json
import re
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import checks, server

app = FastAPI(title="FHIR release check desk")
HERE = Path(__file__).parent
_runs = threading.BoundedSemaphore(3)


class Target(BaseModel):
    build: str = "4.2-rc1"
    defects: list[str] | None = Field(None, max_length=len(server.DEFECTS))


class Custom(Target):
    path: str = Field(max_length=120)
    field: str = Field(max_length=80)
    equals: str = Field(max_length=80)


def _defects(t: Target):
    if t.build not in server.BUILDS:
        raise HTTPException(422, "build: unknown build")
    chosen = server.BUILDS[t.build]["defects"] if t.defects is None else t.defects
    if not set(chosen) <= set(server.DEFECTS):
        raise HTTPException(422, "defects: unknown defect")
    return set(chosen)


def _sender(defects):
    def send(method, path, query, headers, body):
        return server.handle(method, path, query, headers, body, defects)
    return send


def _run(defects):
    if not _runs.acquire(timeout=30):
        raise HTTPException(503, "busy: try again in a moment")
    try:
        return checks.run_suite(_sender(defects))
    finally:
        _runs.release()


@app.middleware("http")
async def no_store(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/info")
def info():
    return {"builds": server.BUILDS, "defects": server.DEFECTS,
            "checks": [{k: c[k] for k in ("id", "type", "severity", "title")} for c in checks.CHECKS]}


@app.post("/api/run")
def run(t: Target, request: Request):
    results = _run(_defects(t))
    base = f"https://{request.headers.get('host', 'localhost')}/fhir/{t.build}"
    for r in results:
        if not r["passed"]:
            r["report"] = checks.defect_report(r, base)
        for x in r["exchanges"]:
            x["answer"] = json.dumps(x["answer"])[:600]
        r["exchanges"] = r["exchanges"][-4:]
    return {"build": t.build, "verdict": checks.verdict(results), "results": results,
            "junit": checks.junit(results)}


@app.post("/api/prove")
def prove():
    clean = [r["id"] for r in _run(set()) if not r["passed"]]
    rows = [{"defect": d, "title": title, "caught_by": [r["id"] for r in _run({d}) if not r["passed"]]}
            for d, title in server.DEFECTS.items()]
    return {"clean_failures": clean, "rows": rows}


def pick(value, dotted):
    for part in dotted.split("."):
        if isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        elif isinstance(value, dict) and part in value:
            value = value[part]
        else:
            return False, None
    return True, value


@app.post("/api/check")
def custom(c: Custom):
    defects = _defects(c)
    m = re.fullmatch(r"\s*/?((?:Patient|Observation|metadata)[^?\s]*)(?:\?(\S*))?\s*", c.path)
    if not m:
        raise HTTPException(422, "path: start with Patient, Observation or metadata")
    query = dict(p.partition("=")[::2] for p in (m[2] or "").split("&") if p)
    status, _, body = server.handle("GET", m[1], query, {"Authorization": f"Bearer {server.TOKEN}"}, None, defects)
    found, value = pick(body, c.field.strip())
    actual = value if isinstance(value, str) else json.dumps(value)
    return {"passed": found and actual == c.equals, "status": status, "found": found,
            "actual": actual[:400] if found else None, "answer": json.dumps(body, indent=1)[:2000]}


@app.get("/download/release_checks.py")
def download():
    return PlainTextResponse((HERE / "checks.py").read_text(),
                             headers={"Content-Disposition": "attachment; filename=release_checks.py"})


@app.api_route("/fhir/{build}/{path:path}", methods=["GET", "POST"])
async def fhir(build: str, path: str, request: Request):
    if build not in server.BUILDS:
        raise HTTPException(404, "unknown build")
    body = None
    if request.method == "POST":
        raw = b""
        async for chunk in request.stream():
            raw += chunk
            if len(raw) > 4096:
                raise HTTPException(413, "body too large")
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            body = None
    status, headers, answer = await run_in_threadpool(
        server.handle, request.method, path, dict(request.query_params), dict(request.headers), body,
        server.BUILDS[build]["defects"])
    return JSONResponse(answer, status, headers, media_type="application/fhir+json")
