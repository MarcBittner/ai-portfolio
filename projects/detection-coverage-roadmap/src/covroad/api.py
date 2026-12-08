import threading
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, draft, engine, evaluate, model, roadmap


class Store:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self):
        with self.lock:
            self.rules = engine.load_rules()
            self.statuses = {sid: s[2] for sid, s in data.SOURCES.items()}
            self.audit: list[dict] = []

    def log(self, who: str, what: str):
        self.audit.append({"at": time.strftime("%H:%M:%S", time.gmtime()), "who": who, "what": what})
        del self.audit[:-100]


app = FastAPI(title="Detection coverage roadmap")
store = Store()


class DraftIn(BaseModel):
    technique: str
    use_model: bool = True


class RuleIn(BaseModel):
    rule: dict


class MergeIn(RuleIn):
    approver: str = Field(default="", max_length=60)


class SourceIn(BaseModel):
    source: str


@app.get("/health")
def health():
    return {"status": "ok", "gateway": bool(model.gateway_url())}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/state")
def state():
    with store.lock:
        rows = engine.coverage(store.rules, store.statuses)
        return {"summary": engine.summary(rows), "coverage": rows, "roadmap": roadmap.plan(rows, store.statuses),
                "catalog": roadmap.catalog(rows, store.statuses), "rules": list(store.rules.values()), "audit": store.audit[::-1]}


def _technique(tid: str):
    if tid not in data.BY_ID:
        raise HTTPException(404, "unknown technique")
    return data.BY_ID[tid]


@app.post("/api/draft")
def make_draft(body: DraftIn, request: Request):
    _technique(body.technique)
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0]
    result = draft.draft(body.technique, dict(store.statuses), body.use_model, visitor)
    with store.lock:
        store.log(result["origin"], f"drafted {result['rule']['id']}: gate {'passed' if result['gate']['passed'] else 'failed'}")
    return result


@app.post("/api/gate")
def run_gate(body: RuleIn):
    return engine.gate(body.rule, store.statuses)


@app.post("/api/merge")
def merge(body: MergeIn):
    approver = body.approver.strip()
    if not approver:
        raise HTTPException(409, "A named human approver is required.")
    with store.lock:
        result = engine.gate(body.rule, store.statuses)
        rid = str(body.rule.get("id", ""))[:80]
        if not result["passed"]:
            store.log(approver, f"merge of {rid} refused: gate failed")
            raise HTTPException(409, "The quality gate fails, so this rule cannot be merged.")
        # One live rule per technique: a merge replaces the broken or noisy one.
        store.rules = {k: v for k, v in store.rules.items() if v["technique"] != body.rule["technique"]}
        store.rules[rid] = body.rule
        store.log(approver, f"approved and merged {rid}")
    return state()


@app.post("/api/onboard")
def onboard(body: SourceIn):
    if body.source not in data.SOURCES:
        raise HTTPException(404, "unknown source")
    with store.lock:
        store.statuses[body.source] = "ready"
        store.log("platform", f"onboarded and normalised {body.source} (simulated)")
    return state()


@app.post("/api/brief")
def brief(request: Request):
    with store.lock:
        rows = engine.coverage(store.rules, store.statuses)
        summary, items = engine.summary(rows), roadmap.plan(rows, store.statuses)
    facts = roadmap.facts(summary, items)
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0]
    reply = model.chat("You brief a security leadership team. Write 3 short sentences from these facts only. Copy numbers exactly. No lists.",
                       facts, 140, visitor)
    out = {"facts": facts, "origin": "template", "text": roadmap.template_brief(summary, items), "rejected": "", "tier": "", "label": ""}
    if not reply or "text" not in reply or reply["tier"] == "offline":
        out["rejected"] = "no live model answered" + (f" ({reply['error']})" if reply and "error" in reply else "")
        return out
    out.update(tier=reply["tier"], label=reply["label"], model=reply["model"])
    invented = roadmap.check_brief(reply["text"], facts)
    if invented:
        out["rejected"] = "model used figures that are not in the facts: " + ", ".join(invented)
    else:
        out.update(origin="model", text=reply["text"])
    return out


@app.get("/api/eval")
def eval_report():
    return evaluate.report()


@app.post("/api/reset")
def reset():
    store.reset()
    return state()
