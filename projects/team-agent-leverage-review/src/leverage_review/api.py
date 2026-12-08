"""FastAPI service. Everything is computed in memory from the synthetic team."""

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from leverage_review import __version__, brief, data, evalrun, llm
from leverage_review.measure import measure, team_total

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="team-agent-leverage-review", version=__version__)

D = data.build()
NAMES = {p["uid"]: p["name"] for p in D["people"]}
CLAIMS = {p["uid"]: p["claimed_pct"] for p in D["people"]}
MEASURED = {u: measure(u, D["prs"], CLAIMS[u]) for u in NAMES}
_eval: dict = {}


class BriefReq(BaseModel):
    model: bool = False


def engineer(uid: str) -> dict:
    if uid not in NAMES:
        raise HTTPException(404, "unknown engineer")
    return MEASURED[uid]


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/team")
def team():
    rows = [{"name": NAMES[u], **m} for u, m in MEASURED.items()]
    return {
        "rows": rows,
        "total": team_total(rows),
        "weeks": data.WEEKS,
        "gateway": bool(llm.GATEWAY),
    }


@app.get("/api/engineer/{uid}")
def detail(uid: str):
    m = engineer(uid)
    prs = [p for p in D["prs"] if p["uid"] == uid]
    return {
        "name": NAMES[uid],
        "measure": m,
        "prs": prs,
        "brief": brief.rules_brief(D["prs"], m, NAMES[uid]),
    }


@app.post("/api/engineer/{uid}/brief")
def model_brief(uid: str, req: BriefReq, x_visitor_id: str = Header(default="")):
    m = engineer(uid)
    rules = brief.rules_brief(D["prs"], m, NAMES[uid])
    if m["verdict"] == "TOO_LITTLE" or not req.model:
        return {"source": "rules", "brief": rules, "note": "written by code from the numbers"}
    f = brief.facts(D["prs"], m)
    mine = [p for p in D["prs"] if p["uid"] == uid]
    try:
        out, problems, tier, label = llm.model_brief(
            NAMES[uid], rules, mine, f, m["verdict"], x_visitor_id
        )
    except llm.GatewayUnavailable as e:
        return {
            "source": "rules",
            "brief": rules,
            "note": f"model unavailable ({e}); showing the rules brief",
        }
    if out is None:
        return {
            "source": "rules",
            "brief": rules,
            "rejected": problems,
            "tier": tier,
            "label": label,
            "note": "the model's wording was rejected by the checks; showing the rules brief",
        }
    return {
        "source": "model",
        "brief": out,
        "tier": tier,
        "label": label,
        "note": "model wording, every number and PR id verified against the measurement",
    }


@app.get("/api/engineer/{uid}/attacks")
def attacks(uid: str):
    m = engineer(uid)
    if m["verdict"] == "TOO_LITTLE":
        raise HTTPException(409, "no measurement for this engineer, nothing to check against")
    return {"cases": evalrun.attacks(D["prs"], m, NAMES[uid])}


@app.get("/api/eval")
def eval_report():
    if not _eval:
        _eval.update(evalrun.verdict_eval())
    return _eval


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
