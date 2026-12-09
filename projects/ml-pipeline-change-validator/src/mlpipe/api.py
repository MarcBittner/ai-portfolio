"""FastAPI service: run a pipeline change and gate it against the cached baseline run."""

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from mlpipe import __version__, gate, llm, pipeline
from mlpipe import scenarios as sc

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="ml-pipeline-change-validator", version=__version__)


class RunReq(BaseModel):
    scenario: str
    resume: bool = False
    model: bool = False


def rules_note(name: str, g: dict) -> str:
    if g["verdict"] == "ACCEPT":
        return f"{sc.SCENARIOS[name]['title']}: ACCEPT. Every quality check is within its limit."
    return f"{sc.SCENARIOS[name]['title']}: REJECT. " + "; ".join(g["reasons"]) + "."


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/scenarios")
def scenarios():
    return [{"id": k, "title": v["title"], "blurb": v["blurb"]} for k, v in sc.SCENARIOS.items()]


@app.post("/api/run")
def run(req: RunReq, x_visitor_id: str = Header(default="")):
    if req.scenario not in sc.SCENARIOS:
        raise HTTPException(422, "unknown scenario")
    base = pipeline.run(sc.config("baseline"))
    fail_at = None if req.resume else sc.SCENARIOS[req.scenario]["fail_at"]
    cand = pipeline.run(sc.config(req.scenario), fail_at)
    out = {"scenario": req.scenario, "baseline_log": base["log"], "log": cand["log"], "ok": cand["ok"]}
    if not cand["ok"]:
        out["gate"] = {"verdict": "NO_RESULT", "reasons": [cand["log"][-1]["why"]], "groups": []}
        out["note"], out["source"], out["status"] = (
            f"{cand['log'][-1]['why']}. Nothing to compare; fix the cause and re-run.", "rules",
            "written by code")
        return out
    g = gate.compare(base["metrics"], cand["metrics"])
    rules = rules_note(req.scenario, g)
    out.update(gate=g, rows=cand["rows"], dropped=cand["dropped"], model_hash=cand["model_hash"],
               note=rules, source="rules", status="written by code")
    if req.model:
        try:
            m = llm.note(rules, g["verdict"], x_visitor_id)
        except llm.GatewayUnavailable as e:
            out["status"] = f"model unavailable ({e}); showing the code-written note"
        else:
            out.update(tier=m["tier"], label=m["label"])
            if m["problems"]:
                out.update(status="model wording rejected by the checks", rejected=m["problems"],
                           rejected_text=m["text"])
            else:
                out.update(note=m["text"], source="model",
                           status="model wording, numbers and verdict checked against the comparison")
    return out


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
