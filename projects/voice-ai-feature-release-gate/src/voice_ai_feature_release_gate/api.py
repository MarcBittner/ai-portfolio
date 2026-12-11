import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import core, gateway
from .data import FEATURES

app = FastAPI(title="Voice AI feature security release gate")
INDEX = Path(__file__).parent / "static" / "index.html"


class ReviewIn(BaseModel):
    feature_id: str = Field(max_length=60)
    fixes: list[str] = Field(default_factory=list, max_length=10)
    exceptions: list[str] = Field(default_factory=list, max_length=10)


def _review(body: ReviewIn) -> dict:
    try:
        return core.review(body.feature_id, body.fixes, body.exceptions)
    except KeyError as e:
        raise HTTPException(404, f"unknown feature or finding: {e.args[0]}") from e


@app.get("/health")
def health():
    return {"status": "ok", "features": len(FEATURES)}


@app.get("/", response_class=HTMLResponse)
def index():
    return INDEX.read_text(encoding="utf-8")


@app.get("/api/features")
def features():
    return [{k: f[k] for k in ("id", "name", "team", "summary")} for f in FEATURES]


@app.post("/api/review")
def review(body: ReviewIn):
    return _review(body)


@app.get("/api/eval")
def eval_():
    return core.filter_eval()


def template_note(r: dict) -> str:
    name = r["feature"]["name"]
    open_ = [f for f in r["findings"] if not f["excepted"]]
    if not open_:
        return f"{name} can be released: {r['verdict'].lower()}."
    return (f"{name} is held back by {len(open_)} open finding(s). First to fix: "
            f"{open_[0]['id']}, {open_[0]['title'].lower()}. {open_[0]['fix']}")


def note_is_faithful(text: str, r: dict) -> bool:
    ids = {f["id"] for f in r["findings"] if not f["excepted"]}
    cited = set(re.findall(r"\b(?:PI|RA|TP)-\d+\b", text))
    claims_go = re.search(r"\b(can ship|ready to (ship|release)|approved|can be released)\b", text, re.I)
    return bool(cited) and cited <= ids and not (ids and claims_go)


@app.post("/api/note")
def note(body: ReviewIn, request: Request):
    r = _review(body)
    fallback = {"text": template_note(r), "source": "template (code)", "why": ""}
    if not any(not f["excepted"] for f in r["findings"]):
        return fallback | {"why": "nothing open, so no model call"}
    facts = "\n".join(f"{f['id']}: {f['title']}. Fix: {f['fix']}" for f in r["findings"] if not f["excepted"])
    try:
        text, tier, label = gateway.chat(
            "You write two plain sentences to an engineering leader about a blocked release. "
            "Use only the findings given and cite their ids. Never say it can ship.",
            f"Feature: {r['feature']['name']}\n{facts}",
            visitor=request.headers.get("x-forwarded-for", "")[:60],
        )
    except gateway.GatewayError as e:
        return fallback | {"why": f"model unavailable: {e}"}
    if not note_is_faithful(text, r):
        return fallback | {"why": f"model answer ({tier}) failed the citation check and was discarded"}
    return {"text": text.strip(), "source": f"model, {label or tier}", "why": "passed the citation check"}
