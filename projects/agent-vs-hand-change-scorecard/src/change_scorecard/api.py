"""FastAPI service. Everything is computed in memory from the synthetic quarter."""

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from change_scorecard import __version__, data, evalrun, llm, report
from change_scorecard.measure import bar_misses, measure, side, split_by_employment

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="agent-vs-hand-change-scorecard", version=__version__)

CHANGES = data.build()
AREAS = {a.key: a for a in data.AREAS}
ROWS = [{"name": a.name, "stack": a.stack, **measure(a.key, CHANGES)} for a in data.AREAS]
NOTE = report.rules_note(CHANGES)
_eval: dict = {}


class NoteReq(BaseModel):
    model: bool = False


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/scorecard")
def scorecard():
    return {
        "areas": ROWS,
        "team": {
            "agent": side([c for c in CHANGES if c["agent"]]),
            "hand": side([c for c in CHANGES if not c["agent"]]),
        },
        "employment": split_by_employment(CHANGES),
        "changes": len(CHANGES),
        "weeks": data.WEEKS,
    }


@app.get("/api/area/{key}")
def area(key: str):
    if key not in AREAS:
        raise HTTPException(404, "unknown area")
    return {
        **next(r for r in ROWS if r["area"] == key),
        "bar_misses": bar_misses(key, CHANGES),
    }


@app.get("/api/note")
def note():
    return {"source": "rules", "note": NOTE}


@app.post("/api/note")
def model_note(req: NoteReq, x_visitor_id: str = Header(default="")):
    fallback = {"source": "rules", "note": NOTE}
    if not req.model:
        return {**fallback, "why": "written by code from the numbers"}
    titles = [f"{c['id']}: {c['title']}" for c in CHANGES if c["id"] in NOTE["cites"]]
    try:
        out, problems, tier, label = llm.model_note(NOTE, titles, x_visitor_id)
    except llm.GatewayUnavailable as e:
        return {**fallback, "why": f"model unavailable ({e}); showing the code-written note"}
    if out is None:
        return {
            **fallback,
            "rejected": problems,
            "tier": tier,
            "label": label,
            "why": "the model's wording failed the checks; showing the code-written note",
        }
    return {
        "source": "model",
        "note": out,
        "tier": tier,
        "label": label,
        "why": "model wording; every number and change id verified",
    }


@app.get("/api/attacks")
def attacks():
    return {"cases": evalrun.attacks(NOTE)}


@app.get("/api/eval")
def eval_report():
    if not _eval:
        _eval.update(evalrun.verdict_eval())
    return _eval


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
