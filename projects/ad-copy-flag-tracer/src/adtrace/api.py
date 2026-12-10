from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, llm, reviews
from .data import SAMPLES
from .evaluate import CANDIDATES, gate
from .rules import AGENTS, INDUSTRIES, RULES, logic

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="ad-copy-flag-tracer", version=__version__)

TRANSLATE_SAMPLES = [
    {"text": 'If an ad mentions a "free trial", it must also say "cancel anytime".',
     "should_flag": "Start your free trial today.", "should_pass": "Start your free trial today. Cancel anytime."},
    {"text": "Ads that talk about cashback have to say that limits apply.",
     "should_flag": "Earn 5% cashback on groceries.", "should_pass": "Earn 5% cashback on groceries, limits apply."},
]


class ReviewIn(BaseModel):
    sample: str | None = None
    industry: str = "fintech"
    text: str = Field(default="", max_length=2000)
    ws: str = Field(default="", max_length=40)


class FeedbackIn(BaseModel):
    verdict: str
    note: str = Field(default="", max_length=300)
    ws: str = Field(default="", max_length=40)


class TranslateIn(BaseModel):
    text: str = Field(min_length=10, max_length=400)
    should_flag: str = Field(min_length=3, max_length=300)
    should_pass: str = Field(min_length=3, max_length=300)
    engine: str = "offline"


def _visitor(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/meta")
def meta() -> dict:
    return {"industries": INDUSTRIES, "agents": AGENTS,
            "samples": {k: {"title": v["title"], "industry": v["industry"]} for k, v in SAMPLES.items()},
            "rules": [{**r, "logic": logic(r)} for r in RULES],
            "candidates": {k: v["title"] for k, v in CANDIDATES.items()},
            "translate_samples": TRANSLATE_SAMPLES}


@app.post("/api/reviews")
def create(body: ReviewIn) -> dict:
    if body.sample:
        s = SAMPLES.get(body.sample)
        if not s:
            raise HTTPException(404, "unknown sample")
        return reviews.create(s["title"], s["industry"], s["text"], body.ws)
    if body.industry not in INDUSTRIES:
        raise HTTPException(422, "unknown industry")
    if len(body.text.strip()) < 10:
        raise HTTPException(422, "Paste at least one sentence of ad copy.")
    return reviews.create("Your ad", body.industry, body.text, body.ws)


@app.post("/api/reviews/{review_id}/flags/{flag_id}/feedback")
def feedback(review_id: str, flag_id: int, body: FeedbackIn) -> dict:
    try:
        return reviews.decide(review_id, flag_id, body.verdict, body.note, body.ws)
    except KeyError:
        raise HTTPException(404, "This review has expired. Run the ad again.") from None
    except StopIteration:
        raise HTTPException(404, "unknown flag") from None
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


@app.get("/api/eval")
def run_eval(candidate: str | None = None, ws: str = "") -> dict:
    try:
        return gate(candidate or None, reviews.feedback(ws))
    except KeyError:
        raise HTTPException(404, "unknown candidate") from None


@app.post("/api/translate")
def translate(body: TranslateIn, request: Request) -> dict:
    if body.engine not in ("offline", "model"):
        raise HTTPException(422, "engine must be offline or model")
    return llm.translate(body.text, body.should_flag, body.should_pass, body.engine, _visitor(request))


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
