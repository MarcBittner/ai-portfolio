"""FastAPI service: run a feed batch through the monitor, or put a prototype through the promotion gate."""

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from valpipe import __version__, gate, llm, pipeline
from valpipe import scenarios as sc

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="valuation-feed-monitor", version=__version__)


class Req(BaseModel):
    id: str
    model: bool = False


def add_note(out: dict, facts: str, verdict: str, visitor: str, use_model: bool) -> dict:
    out.update(note=facts, source="rules", status="written by code")
    if not use_model:
        return out
    try:
        m = llm.note(facts, verdict, visitor)
    except llm.GatewayUnavailable as e:
        out["status"] = f"model unavailable ({e}); showing the code-written note"
        return out
    out.update(tier=m["tier"], label=m["label"])
    if m["problems"]:
        out.update(status="model wording rejected by the checks", rejected=m["problems"], rejected_text=m["text"])
    else:
        out.update(note=m["text"], source="model",
                   status="model wording, numbers and verdict checked against the run")
    return out


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/scenarios")
def scenarios():
    return {"feeds": [{"id": k, "title": v["title"], "blurb": v["blurb"]} for k, v in sc.FEEDS.items()],
            "candidates": [{"id": k, "title": v["title"], "blurb": v["blurb"]} for k, v in sc.CANDIDATES.items()]}


@app.post("/api/feed")
def feed(req: Req, x_visitor_id: str = Header(default="")):
    if req.id not in sc.FEEDS:
        raise HTTPException(422, "unknown feed")
    r = pipeline.run(sc.FEEDS[req.id])
    m, b = r["metrics"], r["baseline"]
    facts = (f"{sc.FEEDS[req.id]['title']}: {r['verdict']}. " + ("; ".join(r["reasons"]) + ". " if r["reasons"] else "")
             + f"If scored as is, {m['ppe10']} percent of sales land within 10 percent of the sale price "
             f"against {b['ppe10']} percent at baseline.")
    return add_note(r, facts, r["verdict"], x_visitor_id, req.model)


@app.post("/api/promote")
def promote(req: Req, x_visitor_id: str = Header(default="")):
    if req.id not in sc.CANDIDATES:
        raise HTTPException(422, "unknown prototype")
    c = sc.CANDIDATES[req.id]
    res = gate.evaluate(c["feats"], c["hoods"])
    g = gate.compare(c["feats"], res)
    out = {"result": res, "gate": g}
    facts = (f"{c['title']}: {g['verdict']}. " + ("; ".join(g["reasons"]) + ". " if g["reasons"] else "")
             + f"Within 10 percent of sale price: {res['cand']['ppe10']} percent against "
             f"{res['prod']['ppe10']} percent in production.")
    return add_note(out, facts, g["verdict"], x_visitor_id, req.model)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
