from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ledger import __version__, engine, llm
from ledger.data import GOLDEN, WORKFLOWS

STATIC = Path(__file__).parent / "static"
FIXABLE = {w["id"] for w in WORKFLOWS if w["fix"]}
app = FastAPI(title="AI adoption ledger", version=__version__)
ROUTE_PROMPT = (
    "Route the accident report to one queue. Reply with one word only.\n"
    "injury: a person is hurt or went to hospital.\nglass: only a window or windshield broke.\n"
    "theft: the car or something in it was taken.\ncollision: the car was hit or dented and nobody is hurt."
)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "workflows": len(WORKFLOWS), "gateway": llm.configured()}


class Fixes(BaseModel):
    fixed: list[str] = Field(default_factory=list, max_length=20)


def _book(f: Fixes) -> dict:
    unknown = set(f.fixed) - FIXABLE
    if unknown:
        raise HTTPException(404, f"no proposed fix for {sorted(unknown)}")
    return engine.ledger(set(f.fixed))


@app.post("/api/ledger")
def ledger(f: Fixes) -> dict:
    return _book(f)


@app.get("/api/golden")
def golden() -> list[dict]:
    return GOLDEN


class Case(BaseModel):
    index: int = Field(ge=0, lt=len(GOLDEN))


@app.post("/api/live-eval")
def live_eval(c: Case, request: Request) -> dict:
    case = GOLDEN[c.index]
    system = ROUTE_PROMPT
    try:
        out = llm.chat(system, case["report"], _visitor(request), max_tokens=8, timeout=60)
        got, source, raw, by_model = engine.parse_queue(out["text"]), out["label"] or out["tier"], out["text"].strip()[:60], True
    except llm.GatewayUnavailable:
        got, source, raw, by_model = engine.keyword_queue(case["report"]), "keyword rule (no model available)", "", False
    return {"want": case["want"], "got": got, "pass": got == case["want"], "source": source, "raw": raw, "by_model": by_model}


@app.post("/api/update")
def update(f: Fixes, request: Request) -> dict:
    book = _book(f)
    plain = engine.template_update(book)
    system = "In one sentence, tell company leaders what to do first about these AI workflows. Plain words. Do not use any numbers."
    try:
        out = llm.chat(system, engine.decisions(book), _visitor(request), max_tokens=60)
    except llm.GatewayUnavailable:
        return {"text": plain, "advice": "", "note": "No model was available, so there is no suggestion this time."}
    advice = out["text"].strip()
    if not advice or engine.has_figures(advice):
        return {"text": plain, "advice": "", "note": "The model put a figure in its suggestion, so it was thrown away. Figures come only from the ledger."}
    return {"text": plain, "advice": advice, "note": f"Suggestion written by: {out['label'] or out['tier']}. Check it against the decisions above."}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
