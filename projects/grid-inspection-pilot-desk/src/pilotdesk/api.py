"""FastAPI service: scope, validate, work orders, security Q&A, eval and the static page.
State is in memory; datasets are regenerated from their seed."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from pilotdesk import __version__, evaluate, facts, llm, narrate, quality, scope, validate, workorders
from pilotdesk.data import CLASSES, DATASETS, generate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="grid-inspection-pilot-desk", version=__version__)
_eval: dict = {}
LABELS = {k: v["label"] for k, v in CLASSES.items()}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


class Profile(BaseModel):
    preset: str
    asset_system: str | None = None
    gis: str | None = None
    storage: str | None = None
    imagery: list[str] | None = None
    images_per_month: int | None = None
    min_precision: float = Field(0.8, ge=0.5, le=0.99)
    target_recall: float = Field(0.85, ge=0.3, le=0.99)
    threshold: float | None = None


class DeliverReq(Profile):
    approved: list[str] = []
    repeat: bool = False
    tamper: bool = False
    fail_first: bool = False


class AskReq(BaseModel):
    question: str = Field(max_length=300)


@lru_cache(maxsize=8)
def _dataset(name: str, seed: int = 0) -> tuple[dict, dict]:
    ds = generate(name, seed)
    return ds, quality.clean(ds)


def _prep(req: Profile) -> dict:
    if req.preset not in scope.PRESETS:
        raise HTTPException(404, f"unknown preset {req.preset!r}")
    prof = scope.resolve(req.preset, req.model_dump(exclude={"preset", "min_precision", "target_recall", "threshold"}))
    ds, cleaned = _dataset(prof["dataset"])
    rows = validate.sweep(cleaned, ds["truth"])
    pick = validate.pick(rows, req.min_precision)
    if req.threshold is not None:
        pick = next((r for r in rows if r["threshold"] == round(req.threshold, 2)), pick)
    return {"profile": prof, "ds": ds, "cleaned": cleaned, "rows": rows, "pick": pick,
            "verdicts": validate.verdicts(pick, req.target_recall, req.min_precision)}


def _map(p: dict) -> dict:
    ds, cleaned, thr = p["ds"], p["cleaned"], p["pick"]["threshold"]
    flagged = {(d["image_id"], d["cls"]) for d in cleaned["detections"] if d["conf"] >= thr}
    truth = {(i, c) for i, c in ds["truth"].items() if c and i in cleaned["images"]}
    pts = []
    for key, kind in [(k, "tp") for k in flagged & truth] + [(k, "fp") for k in flagged - truth] + \
                     [(k, "fn") for k in truth - flagged]:
        img = cleaned["images"].get(key[0])
        if img:
            pts.append({"image_id": key[0], "cls": key[1], "kind": kind, "lat": img["lat"], "lon": img["lon"],
                        "asset_id": img["asset_id"], "drift_m": img["drift_m"]})
    return {"assets": [{"id": a["id"], "lat": a["lat"], "lon": a["lon"]} for a in ds["assets"]], "points": pts}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "datasets": len(DATASETS), "gateway": llm.configured()}


@app.get("/api/presets")
def presets() -> dict:
    return {"presets": {k: {**v, "label": v["name"]} for k, v in scope.PRESETS.items()}, "options": scope.OPTIONS,
            "classes": LABELS, "questions": SAMPLE_QUESTIONS}


SAMPLE_QUESTIONS = ["Does our imagery leave our network?", "Can someone alter the webhook payload in transit?",
                    "Could it create the same work order twice?", "Can you connect to our SCADA system?",
                    "What does the contract cost?"]


@app.post("/api/scope")
def scope_(req: Profile) -> dict:
    p = _prep(req)
    q = quality.report(p["ds"])
    flagged_rate = p["pick"]["flagged"] / max(p["pick"]["images"], 1)
    return {"profile": p["profile"], "quality": q, "sizing": scope.size(p["profile"], q, flagged_rate),
            "operating_point": {"threshold": p["pick"]["threshold"], "precision": p["pick"]["precision"],
                                "recall": p["pick"]["recall"]}}


@app.post("/api/scope/memo")
def memo(req: Profile, request: Request) -> dict:
    p = _prep(req)
    q = quality.report(p["ds"])
    sc = scope.size(p["profile"], q, p["pick"]["flagged"] / max(p["pick"]["images"], 1))
    text, ids, det, must = narrate.memo_facts(sc, p["verdicts"], p["pick"], LABELS)
    return narrate.narrate(narrate.MEMO_SYSTEM, text, ids, det, _visitor(request), must=(must,))


@app.post("/api/validate")
def validate_(req: Profile) -> dict:
    p = _prep(req)
    return {"quality": quality.report(p["ds"]), "sweep": [{k: r[k] for k in ("threshold", "precision", "recall", "flagged")}
                                                         for r in p["rows"]],
            "pick": p["pick"], "verdicts": p["verdicts"], "labels": LABELS,
            "targets": {"min_precision": req.min_precision, "target_recall": req.target_recall}, "map": _map(p)}


@app.post("/api/workorders/propose")
def propose(req: Profile) -> dict:
    p = _prep(req)
    out = workorders.propose(p["cleaned"], p["pick"]["threshold"])
    return {"threshold": p["pick"]["threshold"], "orders": out["orders"][:12], "total_orders": len(out["orders"]),
            "held": out["held"][:8], "held_total": len(out["held"])}


@app.post("/api/workorders/deliver")
def deliver(req: DeliverReq) -> dict:
    p = _prep(req)
    orders = workorders.propose(p["cleaned"], p["pick"]["threshold"])["orders"][:12]
    fail = {orders[0]["idempotency_key"]} if req.fail_first and orders else set()
    system = workorders.SimulatedAssetSystem(fail_once=fail)
    rounds = [workorders.deliver(orders, req.approved, system, tamper=req.tamper)]
    if req.repeat:
        rounds.append(workorders.deliver(orders, req.approved, system))
    return {"rounds": rounds, "created_in_target": len(system.created)}


@app.post("/api/ask")
def ask(req: AskReq, request: Request) -> dict:
    r = facts.retrieve(req.question)
    if not r["answerable"]:
        return {**r, "text": "Not in the facts table. I would not guess: this goes to the CTO or the security team.",
                "source": "abstained", "label": "No model call: nothing in the facts table matches well enough."}
    text, ids, det = narrate.answer_facts(r["facts"])
    prompt = f"Question: {req.question}\nFacts:\n{text}"
    return {**r, **narrate.narrate(narrate.ANSWER_SYSTEM, text, ids, det, _visitor(request), prompt=prompt)}


@app.get("/api/eval")
def eval_report() -> dict:
    if not _eval:
        rep = evaluate.evaluate()
        _eval.update(rep, table=evaluate.table(rep))
    return _eval


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
