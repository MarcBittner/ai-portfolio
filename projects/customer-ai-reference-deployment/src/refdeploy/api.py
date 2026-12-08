from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from refdeploy import __version__, agent, evals, gateway
from refdeploy.data import CONFIG_LABELS, DOCS, ROLES, SAMPLES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="customer-ai-reference-deployment", version=__version__)


class Ask(BaseModel):
    message: str = Field(min_length=2, max_length=400)
    role: str = Field(pattern="^(customer|agent|finance)$")
    config: str = Field(default="normal", pattern="^(normal|acl_off|both_off|injection_off|redaction_off)$")
    use_model: bool = False


class EvalReq(BaseModel):
    config: str = Field(default="normal", pattern="^(normal|acl_off|both_off|injection_off|redaction_off)$")


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "documents": len(DOCS)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/setup")
def setup() -> dict:
    return {"samples": SAMPLES, "configs": CONFIG_LABELS, "roles": {k: sorted(v) for k, v in ROLES.items()}, "gateway": bool(gateway.URL),
            "docs": [{"id": d["id"], "title": d["title"], "acl": d["acl"]} for d in DOCS], "counters": agent.COUNTERS}


@app.post("/api/ask")
def ask(body: Ask, request: Request) -> dict:
    res = agent.handle(body.message, body.role, body.config, body.use_model, _visitor(request))
    res.pop("entry", None)
    res["counters"] = dict(agent.COUNTERS)
    return res


@app.get("/api/audit")
def audit() -> list[dict]:
    return list(agent.AUDIT)[:40]


@app.post("/api/eval")
def run_eval(body: EvalReq) -> dict:
    return evals.run(body.config)
