"""FastAPI app: shop day board with verified customer texts, and the team's release gate."""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, core, gateway, shop
from .evaluate import load_baseline, run

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="repair-shop-day-board", version=__version__)


class CheckIn(BaseModel):
    case_id: str | None = None
    facts: dict | None = None
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


class TextIn(BaseModel):
    order_id: str
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "orders": len(shop.ORDERS), "rules": len(core.RULES)}


@app.get("/api/config")
def config() -> dict:
    s = core.SPEC
    return {"title": s["title"], "tagline": s["tagline"], "guided": s["guided"], "stages": shop.STAGES,
            "llm_gateway": gateway.configured(), "baseline": load_baseline()["overall"],
            "rates": {"labor": shop.money(shop.LABOR_RATE), "supplies_pct": shop.SUPPLIES_PCT,
                      "supplies_cap": shop.money(shop.SUPPLIES_CAP), "tax_pct": shop.TAX_BP / 100}}


@app.get("/api/board")
def board() -> list[dict]:
    return [{**{k: o[k] for k in ("id", "vehicle", "stage", "concern", "hours_since_sent")}, **shop.review(o)}
            for o in shop.ORDERS]


@app.post("/api/text")
def text(body: TextIn, req: Request) -> dict:
    order = shop.BY_ID.get(body.order_id)
    if not order:
        raise HTTPException(404, "unknown repair order")
    res = shop.review(order)
    offline = shop.offline_text(order, res)
    out = {"order": order["id"], "status": res["status"], "total": shop.money(res["totals"]["total"]),
           "offline": {"text": offline, **shop.verify_text(offline, res)}}
    if body.engine == "llm":
        try:
            t, tier, label = gateway.chat(shop.SYSTEM, shop.build_prompt(order, res), _visitor(req), max_tokens=90)
            out["llm"] = {"ok": True, "text": t.strip(), "tier": tier, "label": label, **shop.verify_text(t, res)}
        except gateway.GatewayError as e:
            out["llm"] = {"ok": False, "error": str(e)}
    return out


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
    out = {**res, "facts": facts, "title": title, "narrative": {"source": "offline", "text": core.offline_narrative(res)}}
    if body.engine == "llm" and res["verdict"] in ("block", "review"):
        try:
            t, tier, label = gateway.chat(core.SYSTEM, core.build_prompt(title, res), _visitor(req))
            out["llm"] = {"ok": True, "text": t, "tier": tier, "label": label, **core.verify(t, set(res["failed"]))}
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
