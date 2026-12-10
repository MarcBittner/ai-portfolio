from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from payauthz import __version__, data, engine, gateway, guard

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="payments-authz-fix-desk", version=__version__)

PR_SYSTEM = ("You are an application security engineer writing a pull request description for the developers who own a payments API. "
             "Write 3 short plain sentences: what was wrong, what the shared library authkit changes, and what was tested. "
             "Use only the facts given and no other numbers.")
ROUTE_SYSTEM = "You triage bug bounty reports. Answer with one endpoint name from the list, exactly as written, and nothing else."


class Draft(BaseModel):
    sample_bad_draft: bool = False


class Report(BaseModel):
    text: str = Field(min_length=10, max_length=1500)


class Source(BaseModel):
    code: str = Field(min_length=1, max_length=4000)


class Attempt(BaseModel):
    endpoint: str = Field(max_length=40)
    caller: str = Field(max_length=40)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _model(g: dict) -> dict:
    return {k: g[k] for k in ("tier", "label", "model", "ms")}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "endpoints": len(data.ENDPOINTS)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/endpoints")
def endpoints() -> dict:
    return {"endpoints": [{k: e[k] for k in ("name", "route", "kind", "severity", "story")} for e in data.ENDPOINTS],
            "callers": [{"id": k, "label": v["label"]} for k, v in data.CALLERS.items()],
            "report": data.SAMPLE_REPORT, "sample": data.CHECK_SAMPLE, "rules": guard.RULES}


@app.post("/api/run")
def run() -> dict:
    return engine.run_all() | {"eval": engine.evaluate()}


@app.get("/api/endpoint/{name}")
def endpoint(name: str) -> dict:
    if name not in data.BY_NAME:
        raise HTTPException(404, "unknown endpoint")
    return engine.replay(name) | {"code": engine.source(name)}


@app.post("/api/attempt")
def attempt(body: Attempt) -> dict:
    e = data.BY_NAME.get(body.endpoint)
    if e is None or body.caller not in data.CALLERS:
        raise HTTPException(404, "unknown endpoint or caller")
    req = (e["attack"] or e["normal"])[1]
    return {"request": req} | {v: engine.call(v, body.endpoint, body.caller, req) for v in engine.VERSIONS}


@app.get("/api/diff")
def diff() -> dict:
    return engine.diff()


@app.post("/api/describe")
def describe(body: Draft, request: Request) -> dict:
    out = {"text": engine.template_description(), "written_by": "template", "model": None}
    if body.sample_bad_draft:
        draft = "authkit fixes all vulnerabilities in the payments API and closes 40 attacks."
    else:
        try:
            ask = f"{engine.facts()}\nBegin your answer with exactly: {engine.run_all()['confirmed']} payment API handlers let a caller"
            g = gateway.chat(PR_SYSTEM, ask, _visitor(request), 140)
        except RuntimeError as e:
            return out | {"note": f"Model not used: {e}. Template text shown."}
        out["model"] = _model(g)
        if g["tier"] == "offline":
            return out | {"note": "The gateway answered from its offline tier (no language model). Template text shown."}
        draft = g["text"]
    bad = engine.check_description(draft)
    if bad:
        return out | {"note": f"Draft rejected: it {bad}. Template text shown.", "rejected_draft": draft.strip()}
    return out | {"text": draft.strip(), "written_by": f"model ({out['model']['tier']} tier)"}


@app.post("/api/triage")
def triage(body: Report, request: Request) -> dict:
    listing = "\n".join(f"{e['name']}: {e['route']}" for e in data.ENDPOINTS)
    picked, by, model, note = "", "keyword match", None, ""
    try:
        g = gateway.chat(ROUTE_SYSTEM, f"Endpoints:\n{listing}\n\nReport:\n{body.text}\n\nEndpoint name:", _visitor(request), 12)
        model = _model(g)
        if g["tier"] != "offline":
            picked = engine.parse_route(g["text"])
            by = f"model ({g['tier']} tier)"
            if not picked:
                note = "The model did not name exactly one known endpoint, so a keyword match was used."
        else:
            note = "The gateway answered from its offline tier (no language model), so a keyword match was used."
    except RuntimeError as e:
        note = f"Model not used: {e}. Keyword match used."
    if not picked:
        picked, by = engine.keyword_route(body.text), "keyword match"
    return {"endpoint": picked, "chosen_by": by, "model": model, "note": note,
            "replay": engine.replay(picked) if picked else None}


@app.post("/api/check")
def check(body: Source) -> dict:
    try:
        hits = guard.check(body.code)
    except (SyntaxError, ValueError, RecursionError) as e:
        raise HTTPException(422, f"not valid Python: {getattr(e, 'msg', type(e).__name__)}") from e
    return {"passed": not hits, "hits": hits}
