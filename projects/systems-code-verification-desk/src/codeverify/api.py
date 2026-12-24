import difflib
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .runner import run_layer, verdict, verify
from .tasks import CATEGORIES, ROOT, UNIT, catalog, layers, source

app = FastAPI(title="systems-code-verification-desk")
WEB = Path(os.environ.get("WEB_DIR", ROOT / "web" / "dist"))


def task_or_404(task_id: str) -> dict:
    task = catalog().get(task_id)
    if not task:
        raise HTTPException(404, "no such task")
    return task


class Review(BaseModel):
    verdict: str = Field(pattern="^(accept|reject)$")
    category: str
    rationale: str = Field(max_length=2000)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/tasks")
def tasks():
    return {
        "categories": CATEGORIES,
        "tasks": [
            {
                **{k: t[k] for k in ("id", "title", "language", "prompt")},
                "candidate": source(t, "candidate"),
                "layers": [{k: layer[k] for k in ("id", "name", "what")} for layer in layers(t)],
            }
            for t in catalog().values()
        ],
    }


@app.post("/api/tasks/{task_id}/unit")
def unit(task_id: str):
    return run_layer(task_or_404(task_id), "candidate", UNIT)


@app.post("/api/tasks/{task_id}/verify")
def full(task_id: str, review: Review):
    task = task_or_404(task_id)
    rationale = review.rationale.strip()
    if len(rationale.split()) < 5:
        raise HTTPException(422, "Write a rationale of at least five words before you see the result.")
    if review.category not in CATEGORIES:
        raise HTTPException(422, "Unknown error category.")
    if (review.verdict == "accept") != (review.category == "none"):
        raise HTTPException(422, "Accept goes with 'No defect'. Reject needs a defect category.")
    candidate = verify(task, "candidate")
    corrected = verify(task, "corrected")
    truth = verdict(candidate)
    correction_holds = verdict(corrected) == "accept"
    before, after = source(task, "candidate"), source(task, "corrected")
    diff = "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), "ai_answer", "corrected", n=3))
    record = None
    if truth and correction_holds:
        record = {
            "task_id": task["id"],
            "language": task["language"],
            "prompt": task["prompt"],
            "model_answer": before,
            "verdict": truth,
            "error_category": task["category"],
            "corrected_solution": after,
            "reviewer_verdict": review.verdict,
            "reviewer_category": review.category,
            "reviewer_rationale": rationale,
            "evidence": [{"layer": r["layer"], "status": r["status"]} for r in candidate],
        }
    return {
        "candidate": candidate,
        "corrected": corrected,
        "truth": truth,
        "category": task["category"],
        "verdict_matches": truth == review.verdict,
        "category_matches": task["category"] == review.category,
        "why": task["why"],
        "diff": diff,
        "record": record,
    }


@app.get("/api/scoreboard")
def scoreboard():
    rows = []
    for task in catalog().values():
        candidate, corrected = verify(task, "candidate"), verify(task, "corrected")
        rows.append({
            "id": task["id"],
            "title": task["title"],
            "language": task["language"],
            "tests_only": verdict(candidate[:1]),
            "full": verdict(candidate),
            "correction": verdict(corrected),
            "category": CATEGORIES[task["category"]],
        })
    return {
        "rows": rows,
        "false_passes": sum(r["tests_only"] == "accept" and r["full"] == "reject" for r in rows),
        "passed_tests": sum(r["tests_only"] == "accept" for r in rows),
    }


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
