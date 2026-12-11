"""FastAPI app: case picker, rule check, verified model explanation, eval table."""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, core, gateway
from .evaluate import load_baseline, run

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="clinical-ai-reference-architecture-review", version=__version__)


class CheckIn(BaseModel):
    case_id: str | None = None
    facts: dict | None = None
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "cases": len(core.CASES), "rules": len(core.RULES)}


@app.get("/api/config")
def config() -> dict:
    s = core.SPEC
    return {"title": s["title"], "tagline": s["tagline"], "intro": s["intro"], "fields": s["fields"],
            "guided": s["guided"], "llm_gateway": gateway.configured(), "baseline": load_baseline()["overall"]}


@app.get("/api/cases")
def cases() -> list[dict]:
    return [{"id": c["id"], "title": c["title"], "facts": c["facts"]} for c in core.CASES]


@app.get("/api/rules")
def rules() -> list[dict]:
    return core.RULES


@app.post("/api/check")
def check(body: CheckIn, req: Request) -> dict:
    if body.case_id:
        case = core.BY_ID.get(body.case_id)
        if not case:
            raise HTTPException(404, "unknown case")
        facts, title = case["facts"], case["title"]
    elif body.facts is not None:
        facts, title = body.facts, "Custom input"
    else:
        raise HTTPException(422, "case_id or facts required")
    res = core.check(facts)
    offline = core.offline_narrative(res)
    out = {**res, "facts": facts, "title": title, "narrative": {"source": "offline", "text": offline}}
    if body.engine == "llm" and res["verdict"] in ("block", "review"):
        try:
            text, tier, label = gateway.chat(core.SYSTEM, core.build_prompt(title, res), _visitor(req))
            v = core.verify(text, set(res["failed"]))
            out["llm"] = {"ok": True, "text": text, "tier": tier, "label": label, **v}
        except gateway.GatewayError as e:
            out["llm"] = {"ok": False, "error": str(e)}
    elif body.engine == "llm":
        out["llm"] = {"ok": False, "error": "model not called: code verdict is " + res["verdict"] + ", nothing to explain"}
    return out


@app.get("/api/eval")
def eval_() -> dict:
    return {**run(), "baseline": load_baseline()["overall"]}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
