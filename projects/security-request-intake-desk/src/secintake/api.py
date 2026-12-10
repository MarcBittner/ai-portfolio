import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from secintake import __version__, engine, gateway
from secintake.data import BACKLOG, DOMAINS, SAMPLES

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}

ROUTE = ("You route a request to one security team. Reply with exactly one word.\n"
         "incident: a leak, stolen key or attack happening now, or a question about logs\n"
         "appsec: review of a new feature, design or code change\n"
         "cloud: infrastructure, storage, database or admin access\n"
         "vuln: a known flaw in a library or system, usually from a scanner\n"
         "vendor: an outside company or tool that would receive our data")
NOTE = ("You write the weekly note for a security team's operating review. Use only the facts given. "
        "Two short sentences: what is late and what to do first. Do not invent numbers or ids.")

app = FastAPI(title="security-request-intake-desk", version=__version__)


class Added(BaseModel):
    id: str = Field(pattern=r"^NEW-\d{1,3}$")
    domain: str = Field(max_length=10)
    text: str = Field(min_length=5, max_length=600)


class State(BaseModel):
    # the server holds no per-visitor state
    week: int = Field(0, ge=0, le=8)
    out: list[str] = Field(default_factory=list, max_length=10)
    closed: list[str] = Field(default_factory=list, max_length=50)
    added: list[Added] = Field(default_factory=list, max_length=20)


class Intake(BaseModel):
    text: str = Field(min_length=5, max_length=600)
    out: list[str] = Field(default_factory=list, max_length=10)


def _card(s: State) -> dict:
    if any(a.domain not in DOMAINS for a in s.added):
        raise HTTPException(422, "unknown domain")
    return engine.scorecard(s.week, s.out, s.closed, [a.model_dump() for a in s.added])


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _spawn(fn) -> dict:
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 200:
        JOBS.pop(next(iter(JOBS)))

    def work():
        try:
            JOBS[job] = {"state": "done"} | fn()
        except Exception as e:
            JOBS[job] = {"state": "done", "failed": f"model step failed ({type(e).__name__})"}

    threading.Thread(target=work, daemon=True).start()
    return {"job": job}


def _ask(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str | None, dict]:
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=max_tokens)
    except RuntimeError as e:
        return None, {"note": f"Model not used: {e}"}
    meta = {"tier": g["tier"], "model": g["model"]}
    if g["tier"] == "offline":
        return None, {"model": meta, "note": "The gateway answered from its offline tier (no language model)"}
    return g["text"], {"model": meta}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "requests": len(BACKLOG)}


@app.get("/api/config")
def config() -> dict:
    people = sorted({d["owner"] for d in DOMAINS.values()})
    return {"samples": SAMPLES, "people": people, "sla_days": engine.SLA_DAYS}


@app.post("/api/scorecard")
def scorecard(body: State) -> dict:
    card = _card(body)
    return card | {"note": engine.template_note(card)}


@app.post("/api/intake")
def intake(body: Intake, request: Request) -> dict:
    """Code answers at once with tier, deadline and owner; the model's team pick follows as a second reading."""
    a = engine.assess(body.text)
    domain = engine.route_by_rules(body.text)
    visitor = _visitor(request)

    def work():
        text, meta = _ask(ROUTE, body.text, visitor, 6)
        pick = engine.parse_domain(text) if text else None
        if text and not pick:
            meta["note"] = f"Reply is not one of the five teams: {text[:60]!r}"
        return meta | {"pick": pick, "pick_name": DOMAINS[pick]["name"] if pick else None,
                       "agrees": pick == domain if pick else None}

    return a | engine.assign(domain, body.out) | {
        "domain": domain, "domain_name": DOMAINS[domain]["name"]} | _spawn(work)


@app.post("/api/note")
def note(body: State, request: Request) -> dict:
    card = _card(body)
    visitor = _visitor(request)

    def work():
        text, meta = _ask(NOTE, engine.facts(card), visitor, 110)
        if not text:
            return meta
        why = engine.verify_note(text, card)
        return meta | {"text": text, "accepted": not why, "check": why}

    return _spawn(work)


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.get("/api/check")
def check() -> dict:
    return engine.evaluate()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
