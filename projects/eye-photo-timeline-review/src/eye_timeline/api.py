from __future__ import annotations

import threading
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from . import llm
from .agent import ACTIONS, assess, draft_with_model
from .data import BY_ID, PATIENTS, PRESETS
from .evals import report
from .images import Shot, png, render
from .vision import PRODUCTION, VERSIONS, analyse


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=report, daemon=True).start()
    yield


app = FastAPI(title="eye-photo-timeline-review", lifespan=lifespan)
STATIC = Path(__file__).parent / "static"
LOCK = threading.Lock()
REVIEWS: list[dict] = []
MAX_REVIEWS = 200


class Upload(BaseModel):
    patient_id: str
    preset: str | None = None
    pain: int = Field(default=1, ge=0, le=10)
    vision_worse: bool = False
    light_sensitive: bool = False
    version: str = PRODUCTION


class DraftIn(Upload):
    use_model: bool = True


class ReviewIn(Upload):
    decision: str
    final_action: str
    note: str = Field(default="", max_length=300)


def _photo_url(shot: Shot) -> str:
    return "/api/photo?" + urlencode(shot.dict())


def _patient(pid: str) -> dict:
    p = BY_ID.get(pid)
    if not p:
        raise HTTPException(404, "unknown patient")
    return p


def _incoming(body: Upload) -> tuple[dict, list[dict], dict]:
    """The patient, the earlier weeks and the new check-in. Without a preset it is the latest stored week."""
    p = _patient(body.patient_id)
    if body.version not in VERSIONS:
        raise HTTPException(400, "unknown version")
    if body.preset is None:
        return p, p["weeks"][:-1], p["weeks"][-1]
    preset = PRESETS.get(body.preset)
    if not preset:
        raise HTTPException(400, "unknown preset")
    shot = Shot(seed=90 + list(PRESETS).index(body.preset), **{k: v for k, v in preset.items() if k != "label"})
    new = {"week": p["weeks"][-1]["week"] + 1, "shot": shot, "pain": body.pain, "vision_worse": body.vision_worse,
           "light_sensitive": body.light_sensitive, "adherence": 0.95}
    return p, p["weeks"], new


def _public_week(w: dict, version: str) -> dict:
    return {**{k: v for k, v in w.items() if k != "shot"}, "photo": _photo_url(w["shot"]),
            "metrics": analyse(w["shot"], version)}


@app.get("/health")
def health() -> dict:
    return {"ok": True, "gateway": llm.enabled()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/photo")
def photo(
    redness: float = Query(0.15, ge=0, le=1),
    spot: float = Query(0.0, ge=0, le=1),
    light: float = Query(1.0, ge=0.2, le=1.8),
    blur: int = Query(0, ge=0, le=6),
    warmth: float = Query(0.0, ge=0, le=1),
    seed: int = Query(1, ge=0, le=999),
) -> Response:
    shot = Shot(redness=redness, spot=spot, light=light, blur=blur, warmth=warmth, seed=seed)
    return Response(png(render(shot)), media_type="image/png", headers={"cache-control": "max-age=86400"})


@app.get("/api/patients")
def patients() -> dict:
    return {
        "patients": [{k: p[k] for k in ("id", "name", "summary", "contact_lens", "treatment")} for p in PATIENTS],
        "presets": {k: v["label"] for k, v in PRESETS.items()},
        "actions": list(ACTIONS),
        "versions": list(VERSIONS),
        "production": PRODUCTION,
    }


@app.post("/api/assess")
def assess_checkin(body: Upload) -> dict:
    p, history, new = _incoming(body)
    return {
        "history": [_public_week(w, body.version) for w in history],
        "new": _public_week(new, body.version),
        "result": assess(p, history, new, body.version),
    }


@app.post("/api/draft")
def draft(body: DraftIn, request: Request) -> dict:
    p, history, new = _incoming(body)
    result = assess(p, history, new, body.version)
    if not body.use_model:
        return {"message": result["message"], "source": result["message_source"]}
    visitor = request.headers.get("x-visitor-id") or (request.client.host if request.client else "")
    return draft_with_model(result, visitor)


@app.post("/api/review")
def review(body: ReviewIn) -> dict:
    if body.decision not in ("confirm", "change", "reject"):
        raise HTTPException(400, "decision must be confirm, change or reject")
    if body.final_action not in ACTIONS:
        raise HTTPException(400, "unknown action")
    if body.version != PRODUCTION:
        raise HTTPException(400, "only the production pipeline writes to the record")
    p, history, new = _incoming(body)
    result = assess(p, history, new, body.version)
    if body.decision == "confirm" and body.final_action != result["action"]:
        raise HTTPException(400, "confirm keeps the proposed action; use change to pick another")
    if body.decision == "change" and body.final_action == result["action"]:
        raise HTTPException(400, "pick a different action, or use confirm")
    rec = {"patient_id": p["id"], "week": new["week"], "proposed": result["action"], "decision": body.decision,
           "final_action": body.final_action, "note": body.note, "pipeline": body.version,
           "metrics": result["metrics"]}
    with LOCK:
        REVIEWS.append(rec)
        del REVIEWS[:-MAX_REVIEWS]
    return stats()


@app.get("/api/review")
def stats() -> dict:
    with LOCK:
        n = len(REVIEWS)
        agreed = sum(r["decision"] == "confirm" for r in REVIEWS)
        return {"total": n, "confirmed": agreed, "agreement": round(agreed / n, 3) if n else None}


@app.get("/api/dataset/{patient_id}")
def dataset(patient_id: str) -> dict:
    """One patient's longitudinal record as flat, timestamped events."""
    p = _patient(patient_id)
    events = []
    for w in p["weeks"]:
        m = analyse(w["shot"], PRODUCTION)
        events += [
            {"week": w["week"], "kind": "image", "source": "patient phone", "pipeline": PRODUCTION,
             "usable": m["usable"], "redness": m["redness"], "opacity": m["opacity"]},
            {"week": w["week"], "kind": "symptom", "source": "patient report", "pain": w["pain"],
             "vision_worse": w["vision_worse"], "light_sensitive": w["light_sensitive"]},
            {"week": w["week"], "kind": "treatment", "source": "dose log", "plan": p["treatment"],
             "adherence": w["adherence"]},
        ]
    with LOCK:
        events += [{"week": r["week"], "kind": "clinician_decision", "source": "optometrist",
                    **{k: r[k] for k in ("proposed", "decision", "final_action", "note", "pipeline")}}
                   for r in REVIEWS if r["patient_id"] == patient_id]
    return {"patient_id": patient_id, "synthetic": True, "events": sorted(events, key=lambda e: e["week"])}


@app.get("/api/eval")
def evaluation() -> dict:
    return report()
