"""FastAPI app: read a brief, compare two designs, have a model phrase the result and check what it said."""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, core, gateway
from .evaluate import run

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="aws-design-tradeoff-planner", version=__version__)


class PlanIn(BaseModel):
    brief: str = Field(default="", max_length=4000)
    overrides: dict = Field(default_factory=dict)
    use_model: bool = False


class SummaryIn(BaseModel):
    brief: str = Field(default="", max_length=4000)
    overrides: dict = Field(default_factory=dict)


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


def _clean(overrides: dict) -> dict:
    out = {}
    for key, value in overrides.items():
        if key == "region_survival" and isinstance(value, bool):
            out[key] = value
        elif key == "compliance" and isinstance(value, list):
            out[key] = [v for v in value if v in ("SOC 2", "PCI", "HIPAA")]
        elif key in core.FIELDS and key not in ("region_survival", "compliance") and isinstance(value, (int, float)) \
                and not isinstance(value, bool) and 0 <= value <= 1e8:
            out[key] = value
    return out


def _plan(brief: str, overrides: dict, model: dict | None = None) -> dict:
    over = _clean(overrides)
    req, source = core.merge({**core.parse_brief(brief), **over}, model, brief)
    source.update(dict.fromkeys(over, "edited"))
    return {"requirements": req, "source": source, **core.plan(req)}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "designs": len(core.DESIGNS)}


@app.get("/api/config")
def config() -> dict:
    return {"samples": core.SAMPLES, "fields": {k: v[0] for k, v in core.FIELDS.items()}, "llm_gateway": gateway.configured()}


@app.post("/api/plan")
def plan(body: PlanIn, req: Request) -> dict:
    model, note = None, None
    if body.use_model:
        try:
            text, tier, label = gateway.chat(core.EXTRACT_SYSTEM, body.brief, _visitor(req), max_tokens=120)
            model, note = core.parse_model_json(text), {"ok": True, "tier": tier, "label": label}
        except gateway.GatewayError as e:
            note = {"ok": False, "error": str(e)}
    return {**_plan(body.brief, body.overrides, model), "model": note}


@app.post("/api/summary")
def summary(body: SummaryIn, req: Request) -> dict:
    facts = core.facts(_plan(body.brief, body.overrides))
    try:
        text, tier, label = gateway.chat(core.SYSTEM, facts, _visitor(req), max_tokens=110)
    except gateway.GatewayError as e:
        return {"text": facts, "source": "template", "reason": f"model unavailable: {e}"}
    invented = core.verify_numbers(text, facts)
    if invented or not text.strip():
        reason = "the model stated numbers that are not in the plan: " + ", ".join(invented) if invented else "empty reply"
        return {"text": facts, "source": "template", "reason": reason, "rejected": text}
    return {"text": text.strip(), "source": "model", "tier": tier, "label": label}


@app.get("/api/eval")
def eval_() -> dict:
    return run()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
