from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from findfix import __version__, data, engine, gateway, guard

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="lambda-finding-fix-desk", version=__version__)

NOTE_SYSTEM = ("You are an application security engineer writing to the developer who wrote a Python Lambda. Write 3 short plain sentences: "
               "what the function does wrong, what an attacker gets, and the change to make. Name the function exactly. "
               "The problem is still open. Use only the facts given and no other numbers.")


class NoteAsk(BaseModel):
    sample_bad_draft: bool = False


class Source(BaseModel):
    code: str = Field(min_length=1, max_length=4000)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _find(fid: str) -> dict:
    f = engine.find(fid)
    if f is None:
        raise HTTPException(404, "unknown finding")
    return f


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "findings": len(data.FINDINGS)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/queue")
def queue() -> dict:
    return {"items": engine.queue(), "reports": sum(len(f["sources"]) for f in data.FINDINGS),
            "sample": data.CHECK_SAMPLE, "rules": guard.RULES}


@app.get("/api/finding/{fid}")
def finding(fid: str) -> dict:
    f = _find(fid)
    return engine.summary(f) | {"code": engine.code(f)}


@app.post("/api/replay/{fid}")
def replay(fid: str) -> dict:
    return engine.replay(_find(fid))


@app.post("/api/note/{fid}")
def note(fid: str, body: NoteAsk, request: Request) -> dict:
    f = _find(fid)
    out = {"text": engine.template_note(f), "written_by": "template", "model": None}
    if body.sample_bad_draft:
        draft = f"{f['before'].__name__} has already been fixed, no action needed."
    else:
        try:
            ask = f"{engine.facts(f)}\nBegin your answer with exactly: In {f['before'].__name__},"
            g = gateway.chat(NOTE_SYSTEM, ask, _visitor(request), 130)
        except RuntimeError as e:
            out["note"] = f"Model not used: {e}. Template text shown."
            return out
        out["model"] = {k: g[k] for k in ("tier", "label", "model", "ms")}
        if g["tier"] == "offline":
            out["note"] = "The gateway answered from its offline tier (no language model). Template text shown."
            return out
        draft = g["text"]
    bad = engine.check_note(draft, f)
    if bad:
        out["note"] = f"Draft rejected: it {bad}. Template text shown."
        out["rejected_draft"] = draft.strip()
    else:
        out["text"], out["written_by"] = draft.strip(), f"model ({out['model']['tier']} tier)"
    return out


@app.post("/api/check")
def check(body: Source) -> dict:
    try:
        hits = guard.check(body.code)
    except (SyntaxError, ValueError, RecursionError) as e:
        raise HTTPException(422, f"not valid Python: {getattr(e, 'msg', type(e).__name__)}") from e
    return {"passed": not hits, "hits": hits}
