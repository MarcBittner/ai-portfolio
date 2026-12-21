from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import pipeline
from .forms import EXPECTED, FORMS, PROFILE, SYNONYMS
from .matcher import MATCHERS, norm

app = FastAPI(title="form-autofill-failure-lab")
STATIC = Path(__file__).parent / "static"
FEEDBACK: list[dict] = []
EXTRA_RULES: dict[str, list[str]] = {}


class FillIn(BaseModel):
    form_id: str
    matcher: str = "v2"


class FeedbackIn(BaseModel):
    form_id: str
    field_id: str
    note: str = ""


class RuleIn(BaseModel):
    key: str
    phrase: str


def fill(form_id: str, matcher: str) -> dict:
    if form_id not in FORMS or matcher not in MATCHERS:
        raise HTTPException(404, "unknown form or matcher")
    results = [MATCHERS[matcher](f) for f in FORMS[form_id]["fields"]]
    expected = EXPECTED[form_id]
    for r in results:
        want = expected[r["id"]]
        r["correct"] = r["key"] == want if r["status"] == "filled" else want is None
        r["expected"] = want
    filled = [r for r in results if r["status"] == "filled"]
    return {"form": FORMS[form_id], "results": results, "matcher": matcher,
            "fill_rate": round(len(filled) / len(results), 2),
            "wrong": [r["id"] for r in filled if not r["correct"]]}


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/forms")
def forms() -> dict:
    return {"forms": {k: v["title"] for k, v in FORMS.items()}, "profile": PROFILE}


@app.post("/api/fill")
def api_fill(body: FillIn) -> dict:
    return fill(body.form_id, body.matcher)


@app.post("/api/rules")
def add_rule(body: RuleIn) -> dict:
    if body.key not in SYNONYMS:
        raise HTTPException(422, "unknown profile key")
    phrase = norm(body.phrase)
    if phrase and phrase not in SYNONYMS[body.key]:
        SYNONYMS[body.key].append(phrase)
        EXTRA_RULES.setdefault(body.key, []).append(phrase)
    return {"rules": EXTRA_RULES}


@app.get("/api/regression")
def regression() -> dict:
    rows = []
    for fid in FORMS:
        for matcher in MATCHERS:
            out = fill(fid, matcher)
            ok = [r for r in out["results"] if r["status"] == "filled" and r["correct"]]
            exp = [k for k in EXPECTED[fid].values() if k]
            rows.append({"form": fid, "matcher": matcher, "expected_fills": len(exp), "correct_fills": len(ok),
                         "wrong_fills": len(out["wrong"]), "pass": len(ok) == len(exp) and not out["wrong"]})
    return {"rows": rows, "all_v2_pass": all(r["pass"] for r in rows if r["matcher"] == "v2")}


@app.post("/api/feedback")
def feedback(body: FeedbackIn) -> dict:
    FEEDBACK.append(body.model_dump())
    return {"count": len(FEEDBACK)}


@app.get("/api/metrics")
def metrics() -> dict:
    return {"feedback": FEEDBACK[-20:], "feedback_count": len(FEEDBACK), "rules_added": EXTRA_RULES}


@app.post("/api/pipeline")
def run_pipeline() -> dict:
    return pipeline.run()


@app.get("/api/ruleset")
def ruleset() -> dict:
    return {"synonyms": SYNONYMS}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
