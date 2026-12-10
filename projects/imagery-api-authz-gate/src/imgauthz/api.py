from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from imgauthz import __version__, gate, gateway, pulls, review, threats

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="imagery-api-authz-gate", version=__version__)


class Comment(BaseModel):
    pr: str = Field(max_length=40)
    sample_bad_draft: bool = False


class Design(BaseModel):
    text: str = Field(min_length=10, max_length=1500)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _known(pr: str) -> str:
    if pr not in pulls.PULLS:
        raise HTTPException(404, "unknown pull request")
    return pr


def _model(g: dict) -> dict:
    return {k: g[k] for k in ("tier", "label", "model", "ms")}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "routes": len(threats.THREATS)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/model")
def model() -> dict:
    rows = [{k: t[k] for k in ("route", "risk", "category", "severity")} | {"tests": len(t["must_refuse"]) + len(t["must_allow"])} for t in threats.THREATS.values()]
    return {"threats": rows, "pulls": [{"id": k, "title": p["title"], "has_fix": bool(p["fix"])} for k, p in pulls.PULLS.items()],
            "design": threats.SAMPLE_DESIGN}


@app.get("/api/gate/{pr}")
def run(pr: str, fixed: bool = False) -> dict:
    result = gate.run(_known(pr), fixed)
    return result | {"log": gate.log(result), "diff": gate.diff(pr, fixed)}


@app.get("/api/eval")
def evaluate() -> dict:
    return gate.evaluate()


@app.post("/api/comment")
def comment(body: Comment, request: Request) -> dict:
    pr = _known(body.pr)
    if gate.run(pr)["passed"]:
        raise HTTPException(409, "this pull request passes the gate, so there is nothing to comment on")
    out = {"text": review.template_comment(pr), "written_by": "template", "model": None}
    if body.sample_bad_draft:
        draft = "Nice work, this looks good and is safe to merge."
    else:
        try:
            g = gateway.chat(review.COMMENT_SYSTEM, f"{review.facts(pr)}\nName the function {review.failed_routes(pr)[0]} in your first sentence.", _visitor(request), 130)
        except RuntimeError as e:
            return out | {"note": f"Model not used: {e}. Template text shown."}
        out["model"] = _model(g)
        if g["tier"] == "offline":
            return out | {"note": "The gateway answered from its offline tier (no language model). Template text shown."}
        draft = g["text"]
    bad = review.check_comment(pr, draft)
    if bad:
        return out | {"note": f"Draft rejected: it {bad}. Template text shown.", "rejected_draft": draft.strip()}
    return out | {"text": draft.strip(), "written_by": f"model ({out['model']['tier']} tier)"}


@app.post("/api/threat-model")
def threat_model(body: Design, request: Request) -> dict:
    by_rule = review.keyword_threats(body.text)
    by_model, info, note = [], None, ""
    listing = "\n".join(f"{k}: {v[0]}" for k, v in threats.CATALOG.items())
    try:
        g = gateway.chat(review.DESIGN_SYSTEM, f"Threat ids:\n{listing}\n\nDesign:\n{body.text}\n\nIds that apply:", _visitor(request), 40)
        info = _model(g)
        if g["tier"] == "offline":
            note = "The gateway answered from its offline tier (no language model). Rules only."
        else:
            by_model = review.parse_threats(g["text"])
            if not by_model:
                note = "The model named no known threat id. Rules only."
    except RuntimeError as e:
        note = f"Model not used: {e}. Rules only."
    found = [{"id": k, "mitigation": threats.CATALOG[k][0], "found_by": [n for n, s in (("rules", by_rule), ("model", by_model)) if k in s]}
             for k in threats.CATALOG if k in by_rule or k in by_model]
    return {"threats": found, "model": info, "note": note}
