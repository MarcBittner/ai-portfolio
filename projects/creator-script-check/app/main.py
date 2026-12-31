from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse

from app import review

STATIC = Path(__file__).parent / "static"
ANSWERS = review.load("answers.json")
ROWS = review.rows()
FIRST = review.rows("first_run_scripts.json", "first_run.json")
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/case")
def case():
    safe = review.first_without_slips(ROWS)
    return {
        "brief": review.load("brief.json"),
        "rows": [{k: v for k, v in r.items() if k != "ai"}
                 | {"ai": {k: r["ai"][k] for k in ("verdict", "rule", "sentence", "sure", "why")}} for r in ROWS],
        "recorded": ANSWERS["recorded"],
        "models": ANSWERS["models"],
        "prompt": ANSWERS["prompt"],
        "alone": review.counts(ROWS, 50),
        "safe": review.counts(ROWS, safe),
        "first": review.counts(FIRST, 50),
        "minutes": review.MINUTES,
        "never": review.NEVER,
    }


@app.get("/api/review")
def api_review(sure: int = Query(ge=50, le=review.NEVER)):
    return review.counts(ROWS, sure)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/{name}")
def static_file(name: str):
    path = STATIC / name
    if name in ("app.js", "style.css") and path.is_file():
        return FileResponse(path)
    return FileResponse(STATIC / "index.html", status_code=404)
