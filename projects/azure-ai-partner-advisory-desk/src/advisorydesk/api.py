import time
import uuid
from collections import defaultdict, deque
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, assess, cost, notes
from .cases import CASES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Azure AI partner advisory desk")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
_calls: dict[str, deque] = defaultdict(deque)
PER_HOUR, ALL_PER_HOUR = 30, 300


class Case(BaseModel):
    title: str = Field(max_length=120)
    ask: str = Field(max_length=400)
    task: Literal["documents", "answers", "chat", "actions"]
    system: Literal["Business Central", "SharePoint", "On-premises ERP"]
    data: Literal["internal", "personal", "financial"]
    writes: Literal["none", "drafts", "posts"]
    audience: Literal["staff", "customers"]
    residency: Literal["EU", "any"]
    users: int = Field(ge=1, le=100_000)
    questions_per_user_day: int = Field(ge=0, le=500)
    pages_per_month: int = Field(ge=0, le=1_000_000)
    documents_gb: int = Field(ge=0, le=2000)
    m365_share: int = Field(ge=0, le=100)


class Assessment(BaseModel):
    case: Case
    small_share: float = Field(0.7, ge=0, le=1)
    prices: dict[str, float] = {}


class Explain(Assessment):
    audience: Literal["owner", "architect"] = "owner"


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)


def visitor(request: Request, response: Response) -> str:
    v = request.cookies.get("visitor", "")[:40]
    if not v:
        v = uuid.uuid4().hex
        response.set_cookie("visitor", v, httponly=True, samesite="lax", max_age=86400)
    return v


def limit(v: str) -> None:
    now = time.time()
    for key, cap in ((v, PER_HOUR), ("*", ALL_PER_HOUR)):
        q = _calls[key]
        while q and now - q[0] > 3600:
            q.popleft()
        if len(q) >= cap:
            raise HTTPException(429, "Model limit reached for this hour. The figures still work.")
    for key in (v, "*"):
        _calls[key].append(now)
    if len(_calls) > 2000:
        _calls.clear()


def evaluate(a: Assessment) -> dict:
    if any(k not in cost.DEFAULTS or not 0 <= v <= 100_000 for k, v in a.prices.items()):
        raise HTTPException(422, "Unknown price or value out of range")
    c = a.case.model_dump()
    found = assess.checks(c)
    opts = cost.options(c, a.prices, a.small_share)
    best = cost.recommend(opts)
    return {"verdict": assess.verdict(found), "checks": found, "options": opts, "recommended": best["name"],
            "capacity": cost.capacity(c, a.prices, a.small_share), "handover": assess.handover(c, found),
            "requests": cost.requests(c)}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/start")
def start():
    return {"cases": CASES, "prices": [{"key": k, "label": label, "value": v} for k, (label, v) in cost.PRICES.items()]}


@app.post("/api/assess")
def run(a: Assessment):
    return evaluate(a)


@app.post("/api/explain")
def explain(a: Explain, request: Request, response: Response):
    v = visitor(request, response)
    limit(v)
    r = evaluate(a)
    best = next(o for o in r["options"] if o["name"] == r["recommended"])
    conditions = " ".join(f["text"] for f in r["checks"] if f["level"] != "ok")
    facts = (f"Question: {a.case.ask}\nVerdict: {r['verdict']}\nSuggested design: {best['name']}\n"
             f"Estimated monthly cost: ${best['monthly']:,.0f}\nEstimated yearly cost: ${best['yearly']:,.0f}\n"
             f"Conditions: {conditions or 'none'}")
    fallback = (f"{r['verdict']}. The design we would start with is {best['name']}, at about "
                f"${best['monthly']:,.0f} a month or ${best['yearly']:,.0f} a year, before build work. "
                + " ".join(f["text"] for f in r["checks"] if f["level"] == "stop"))
    return ai.explain(a.audience, facts, r["verdict"], fallback.strip(), v)


@app.post("/api/ask")
def ask(q: Question, request: Request, response: Response):
    v = visitor(request, response)
    found = notes.search(q.question)
    if not found:
        return {"text": "No guidance note covers this. Hand it to a specialist and record the question.",
                "source": "No model call", "model": False, "checked": "Nothing matched", "notes": []}
    limit(v)
    return {**ai.answer(q.question, found, v), "notes": found}
