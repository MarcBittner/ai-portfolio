from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import answer, audit, data, evals, identity, mapping

HERE = Path(__file__).parent
DEPLOY = HERE / "deploy"
app = FastAPI(title="Permission-aware RAG connector")


class MapReq(BaseModel):
    source: str
    mapping: dict[str, str] | None = None
    use_model: bool = True


class AskReq(BaseModel):
    user: str
    question: str = Field(min_length=1, max_length=300)
    token_attack: str = ""
    acl_age_min: int = Field(0, ge=0, le=10000)
    use_model: bool = True


def visitor(req: Request) -> str:
    return req.headers.get("x-forwarded-for", "").split(",")[0].strip() or (req.client.host if req.client else "")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "records": len(answer.DOCS)}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/setup")
def setup() -> dict:
    return {"users": data.USERS, "questions": [c["q"] for c in data.QUESTIONS], "contract": data.CONTRACT,
            "sources": {k: {"label": v["label"], "fields": list(v["records"][0]), "sample": mapping.mask_sample(v["records"][0])} for k, v in data.SOURCES.items()},
            "files": sorted(str(p.relative_to(DEPLOY)) for p in DEPLOY.rglob("*") if p.is_file())}


@app.post("/api/map")
def map_source(body: MapReq, req: Request) -> dict:
    if body.source not in data.SOURCES:
        raise HTTPException(404, "unknown source")
    manual = {"by": "you", "tier": "none", "label": "", "note": "", "mapping": body.mapping}
    out = manual if body.mapping is not None else mapping.propose(body.source, visitor(req), body.use_model)
    out["result"] = mapping.validate(data.SOURCES[body.source]["records"], out["mapping"])
    return out


@app.post("/api/ask")
def ask(body: AskReq, req: Request) -> dict:
    if body.user not in data.USERS:
        raise HTTPException(404, "unknown user")
    token = identity.mint(body.user, ttl=-1 if body.token_attack == "expired" else 300)
    if body.token_attack == "forged":
        token = identity.forge(token, "hr")
    return answer.ask(token, body.question, body.acl_age_min, visitor(req), body.use_model)


@app.get("/api/audit")
def audit_log(tamper: bool = False) -> dict:
    log = audit.entries()
    if tamper and log:
        # edits a copy, so one visitor cannot corrupt the log another is reading
        log[len(log) // 2]["user"] = "someone-else"
    return {"entries": log[::-1][:12], "chain": audit.verify(log), "tampered_copy": tamper}


@app.post("/api/acceptance")
def acceptance(break_filter: bool = False) -> dict:
    return evals.run(break_filter)


@app.get("/api/file", response_class=PlainTextResponse)
def deploy_file(name: str) -> str:
    path = (DEPLOY / name).resolve()
    if not path.is_relative_to(DEPLOY.resolve()) or not path.is_file():
        raise HTTPException(404, "no such file")
    return path.read_text()
