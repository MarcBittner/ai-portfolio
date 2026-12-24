import hashlib
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ai, plan
from .convert import RULES, convert
from .data import LOOKUPS, SOURCES
from .estate import CONNECTIONS, estate
from .mapping import PATTERNS, read
from .verify import compare

app = FastAPI(title="Informatica conversion desk")
STATIC = Path(__file__).parent / "static"


class Work(BaseModel):
    xml: str = Field(max_length=20000)
    rules: list[str] = Field(default=[], max_length=8)
    drafts: dict[str, str] = Field(default={}, max_length=8)


class Forecast(BaseModel):
    rules: list[str] = Field(default=[], max_length=8)
    signed: list[str] = Field(default=[], max_length=8)
    engineers: int = Field(default=6, ge=1, le=40)
    review_hours: float = Field(default=1.0, ge=0.25, le=8)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"patterns": PATTERNS, "connections": CONNECTIONS,
            "rules": {k: {"title": t, "why": w, "patterns": p} for k, (t, w, p) in RULES.items()}}


@app.get("/api/mappings")
def mappings(pattern: str = "", q: str = "", page: int = 0):
    hits = [m for m in estate() if (not pattern or m["shape"] == pattern) and q.upper() in m["name"].upper()]
    page = max(0, page)
    return {"total": len(hits), "page": page,
            "rows": [{k: m[k] for k in ("name", "shape", "source", "connection")} for m in hits[page * 8:page * 8 + 8]]}


@app.get("/api/mappings/{name}")
def mapping(name: str):
    for m in estate():
        if m["name"] == name:
            rows = SOURCES[m["shape"]]
            return {"name": name, "xml": m["xml"], "connection": m["connection"], "sample": rows,
                    "lookups": {k: v["rows"] for k, v in LOOKUPS.items() if k in m["xml"]}}
    raise HTTPException(404, "no such mapping")


def _work(body: Work) -> tuple:
    try:
        m = read(body.xml)
        out = convert(m, set(body.rules) & set(RULES), body.drafts)
    except (ValueError, KeyError) as ex:
        raise HTTPException(422, f"Cannot convert: {ex}") from None
    return m, out


@app.post("/api/convert")
def do_convert(body: Work):
    m, out = _work(body)
    return {"name": m.name, "pattern": m.pattern, "label": PATTERNS[m.pattern], **out}


@app.post("/api/test")
def test(body: Work):
    m, out = _work(body)
    if out["open_ports"]:
        ports = ", ".join(p["port"] for p in out["open_ports"])
        raise HTTPException(409, f"{ports} still has no SQL. Draft it first.")
    try:
        result = compare(m, out["select"])
    except (ValueError, KeyError, TypeError) as ex:
        raise HTTPException(422, f"Test could not run: {ex}") from None
    evidence = hashlib.sha256(out["statement"].encode()).hexdigest()[:12]
    return {**result, "pattern": m.pattern, "name": m.name, "evidence": evidence}


@app.post("/api/signoff")
def signoff(body: Work):
    result = test(body)
    if not result["passed"]:
        raise HTTPException(409, f"Sent back: {len(result['only_informatica'])} expected row(s) missing and "
                                 f"{len(result['only_snowflake'])} unexpected row(s).")
    return result


@app.post("/api/draft")
def draft(body: Work, request: Request):
    m, out = _work(body)
    if not out["open_ports"]:
        raise HTTPException(409, "every column already has SQL")
    port = out["open_ports"][0]
    try:
        made = ai.draft(port["informatica"], m.columns, request.client.host if request.client else "")
    except RuntimeError as ex:
        raise HTTPException(424, f"No draft: {ex}. Type the SQL expression yourself; the same test applies.") from None
    return {"port": port["port"], **made}


@app.post("/api/forecast")
def forecast(body: Forecast):
    f = plan.forecast(set(body.rules), body.signed, body.engineers, body.review_hours)
    return {**f, "update": plan.update(f, body.engineers)}
