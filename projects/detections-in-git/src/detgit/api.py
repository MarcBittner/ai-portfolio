from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import draft, engine, gateway, pipeline, telemetry

app = FastAPI(title="Detections in Git")
STATIC = Path(__file__).parent / "static"
# Per visitor, so one reviewer's merge never changes another's page.
STATE: OrderedDict[str, dict] = OrderedDict()


class Visitor(BaseModel):
    visitor: str


class Change(Visitor):
    change: str
    approved: bool = False


class Gap(Visitor):
    technique: str
    use_model: bool = True
    approved: bool = False


class Step(Visitor):
    rule: str
    step: int
    approved: bool = False


def _state(visitor: str) -> dict:
    s = STATE.setdefault(visitor[:64], {"changes": [], "added": {}, "drafts": {}, "audit": []})
    STATE.move_to_end(visitor[:64])
    while len(STATE) > 500:
        STATE.popitem(last=False)
    return s


def _rules(s: dict) -> dict:
    return engine.rules_for(s["changes"], s["added"])


@app.get("/health")
def health():
    return {"ok": True, "gateway_configured": gateway.available()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/pipeline")
def pipeline_view():
    raw = telemetry.day()
    events, dead = pipeline.run(raw)
    picked = ["e-ps", "n-tun0", "c-key", "i-spray0"]
    by_id = {e["id"]: e for e in events}
    samples = []
    for eid in picked:
        item = next(i for i in raw if engine._raw_id(i["raw"]) == eid)
        e = by_id[eid]
        samples.append({"source": item["source"], "class": pipeline.CLASS_NAMES[e["class"]], "raw": item["raw"], "normalized": {k: v for k, v in e.items() if v not in ("", 0)}})
    return {"raw": len(raw), "normalized": len(events), "enriched_with_intel": sum(bool(e["intel"]) for e in events), "dead_letter": dead, "samples": samples}


@app.post("/api/replay")
def replay(body: Visitor):
    s = _state(body.visitor)
    rules = _rules(s)
    listing = []
    for r in rules.values():
        sql, params = engine.compile_sql(r)
        listing.append(
            {
                "id": r["id"],
                "title": r["title"],
                "technique": r["technique"],
                "file": {k: v for k, v in r.items() if k != "tests"},
                "sql": sql,
                "params": params,
                "tests": engine.unit_tests(r, r["tests"]),
            }
        )
    return {
        **engine.replay(rules),
        "rules": listing,
        "merged": s["changes"],
        "gaps": sorted(draft.GAPS),
        "changes": [{"id": k, "label": v["label"]} for k, v in engine.CHANGES.items()],
        "audit": s["audit"][-8:],
    }


def _change_ci(s: dict, change: str) -> dict:
    if change not in engine.CHANGES:
        raise HTTPException(404, "unknown change")
    ch = engine.CHANGES[change]
    others = [c for c in s["changes"] if c != change]
    before = engine.rules_for(others, s["added"])
    after = engine.rules_for([*others, change], s["added"])[ch["rule"]]
    return {**engine.ci(after, after["tests"], before, noise_must_fall=True), "label": ch["label"], "rule": ch["rule"], "diff": ch.get("add") or ch.get("set")}


@app.post("/api/check")
def check(body: Change):
    return _change_ci(_state(body.visitor), body.change)


@app.post("/api/merge")
def merge(body: Change):
    s = _state(body.visitor)
    res = _change_ci(s, body.change)
    if not res["pass"]:
        raise HTTPException(409, "CI failed: " + "; ".join(c["detail"] for c in res["checks"] if not c["ok"]))
    if not body.approved:
        raise HTTPException(409, "needs a reviewer's approval")
    if body.change not in s["changes"]:
        s["changes"].append(body.change)
        s["audit"].append(f"merged: {res['label']}")
    return {"ok": True}


def _ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[-1].strip() or (request.client.host if request.client else "")


@app.post("/api/draft")
def make_draft(body: Gap, request: Request):
    if body.technique not in draft.GAPS:
        raise HTTPException(404, "no gap exercise for that technique")
    s = _state(body.visitor)
    out = draft.draft(body.technique, _rules(s), body.use_model, _ip(request))
    s["drafts"][body.technique] = out["rule"]
    return out


@app.post("/api/merge-draft")
def merge_draft(body: Gap):
    s = _state(body.visitor)
    rule = s["drafts"].get(body.technique)
    if not rule:
        raise HTTPException(409, "draft the rule first")
    before = {k: v for k, v in _rules(s).items() if k != rule["id"]}
    if not engine.ci(rule, rule["tests"], before, noise_must_fall=False)["pass"]:
        raise HTTPException(409, "CI failed")
    if not body.approved:
        raise HTTPException(409, "needs a reviewer's approval")
    s["added"][rule["id"]] = rule
    s["audit"].append(f"merged new rule {rule['id']} ({body.technique})")
    return {"ok": True}


@app.post("/api/step")
def playbook_step(body: Step):
    s = _state(body.visitor)
    rule = _rules(s).get(body.rule)
    if not rule or not 0 <= body.step < len(rule["playbook"]):
        raise HTTPException(404, "unknown playbook step")
    step = rule["playbook"][body.step]
    if step["approval"] and not body.approved:
        raise HTTPException(409, "this step changes the client's environment and needs an analyst's approval")
    s["audit"].append(f"{rule['id']}: {step['step']} ({'approved by analyst' if step['approval'] else 'automatic'}, simulated)")
    return {"ok": True, "audit": s["audit"][-8:]}


@app.post("/api/reset")
def reset(body: Visitor):
    STATE.pop(body.visitor[:64], None)
    return {"ok": True}
