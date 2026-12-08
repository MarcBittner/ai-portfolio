from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import __version__, adoption, ai, evaluate, offer, review, roadmap
from .llm import gateway_url
from .samples import BAD_DRAFT, SAMPLES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="msp-service-offer-builder", version=__version__)


class OfferReq(BaseModel):
    text: str = Field(min_length=10, max_length=3000)
    front_tb: float = Field(default=40, gt=0, le=5000)
    workloads: int = Field(default=120, ge=1, le=100000)
    change_pct: float = Field(default=3.0, ge=0, le=30)
    sovereign: bool = False
    frameworks: list[str] = Field(default_factory=list, max_length=5)

    def profile(self) -> dict:
        return {"front_tb": self.front_tb, "workloads": self.workloads, "change_pct": self.change_pct,
                "sovereign": self.sovereign, "frameworks": self.frameworks}


class ReviewReq(OfferReq):
    draft: str = Field(min_length=3, max_length=800)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _warm() -> None:
    """Guided prompts repeat exactly, so replaying them once lets the gateway cache answer the first visitor."""
    for i, s in enumerate(SAMPLES[:3]):
        o = offer.build(s["text"], {k: s[k] for k in ("front_tb", "workloads", "change_pct", "sovereign", "frameworks")})
        ai.narrative(o, f"warmup-{i}")
    for pid in [p["id"] for p in roadmap.PARTNERS]:
        r = roadmap.recommend(pid)
        for rec in r["recommendations"]:
            ai.roadmap_note(rec, r["partner"], "warmup-r")


@app.on_event("startup")
def _startup() -> None:
    if gateway_url():
        threading.Thread(target=_warm, daemon=True).start()


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return {"samples": SAMPLES, "bad_draft": BAD_DRAFT}


@app.post("/api/offer")
def make_offer(req: OfferReq):
    return offer.build(req.text, req.profile())


@app.post("/api/narrative")
def narrative(req: OfferReq, request: Request):
    return ai.narrative(offer.build(req.text, req.profile()), _visitor(request))


@app.post("/api/review")
def review_draft(req: ReviewReq):
    o = offer.build(req.text, req.profile())
    return review.check(req.draft, offer.allowed_numbers(o))


@app.get("/api/adoption")
def adoption_summary():
    return adoption.summary()


@app.get("/api/roadmap/partners")
def partners():
    return roadmap.PARTNERS


@app.get("/api/roadmap/{pid}")
def roadmap_for(pid: str):
    r = roadmap.recommend(pid)
    return r or JSONResponse({"detail": "unknown partner"}, status_code=404)


@app.post("/api/roadmap/{pid}/ai")
def roadmap_ai(pid: str, request: Request):
    r = roadmap.recommend(pid)
    if not r:
        return JSONResponse({"detail": "unknown partner"}, status_code=404)
    v = _visitor(request)
    return {"notes": {rec["id"]: ai.roadmap_note(rec, r["partner"], v) for rec in r["recommendations"]}}


@app.get("/api/eval")
def eval_run():
    return evaluate.run()
