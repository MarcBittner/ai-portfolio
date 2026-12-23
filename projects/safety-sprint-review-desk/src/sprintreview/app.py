from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .data import sample
from .scoring import CRITERIA, feedback, mean_change, proportion_change, rate, severities

CURRENT, PREVIOUS = 7, 6
CHECKS = {"why": "Why it matters", "first": "First experiment", "done": "Done when", "compute": "Compute needed"}
YOU = "You"

app = FastAPI(title="Safety sprint review desk")
lock = Lock()
state = sample()


class Review(BaseModel):
    why: int = Field(ge=1, le=5)
    method: int = Field(ge=1, le=5)
    limits: int = Field(ge=1, le=5)
    finish: int = Field(ge=1, le=5)
    note: str = Field(default="", max_length=300)


class Problem(BaseModel):
    why: str = Field(max_length=300)
    first: str = Field(max_length=300)
    done: str = Field(max_length=300)
    compute: str = Field(max_length=100)


def rated(number):
    """Every submission of a round with its rating, plus the strictness fit for that round."""
    subs = [s for s in state["submissions"] if s["round"] == number]
    ids = {s["id"] for s in subs}
    reviews = [r for r in state["reviews"] if r["submission"] in ids]
    # A one-off reviewer has no history to fit strictness from, so their scores count as given.
    severity = severities([r for r in reviews if r["reviewer"] != YOU])
    severity[YOU] = 0.0
    by_sub = {}
    for r in reviews:
        by_sub.setdefault(r["submission"], []).append(r)
    rows = [dict(s, **rate(by_sub[s["id"]], severity)) for s in subs]
    for row in rows:
        row["missed"] = row["band"] == "Strong yes" and row["intake"] == "Not flagged"
    return rows, severity, by_sub


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/round")
def current_round():
    with lock:
        rows, severity, by_sub = rated(CURRENT)
    count = dict.fromkeys(severity, 0)
    for reviews in by_sub.values():
        for r in reviews:
            count[r["reviewer"]] += 1
    return {
        "round": CURRENT,
        "criteria": CRITERIA,
        "rows": sorted(rows, key=lambda r: -r["calibrated"]),
        "summary": {
            "submissions": len(rows),
            "strong_raw": sum(r["raw_band"] == "Strong yes" for r in rows),
            "strong": sum(r["band"] == "Strong yes" for r in rows),
            "band_changes": sum(r["band"] != r["raw_band"] for r in rows),
            "missed": sum(r["missed"] for r in rows),
            "disagree": sum(r["disagree"] for r in rows),
        },
        "reviewers": [{"name": n, "offset": round(s, 2), "reviews": count[n]} for n, s in sorted(severity.items()) if n != YOU],
    }


def detail(sid):
    rows, severity, by_sub = rated(CURRENT)
    row = next((r for r in rows if r["id"] == sid), None)
    if row is None:
        raise HTTPException(404, "No such submission in this round")
    reviews = by_sub[sid]
    problem = next(p for p in state["problems"] if p["id"] == row["problem"])
    return dict(
        row,
        problem_name=problem["name"],
        reviews=[dict(r, offset=round(severity[r["reviewer"]], 2)) for r in reviews],
        feedback=feedback(row["title"], row, [r["note"] for r in reviews]),
    )


@app.get("/api/submissions/{sid}")
def submission(sid: str):
    with lock:
        return detail(sid)


@app.post("/api/submissions/{sid}/reviews")
def add_review(sid: str, review: Review):
    with lock:
        detail(sid)
        state["reviews"] = [r for r in state["reviews"] if (r["submission"], r["reviewer"]) != (sid, YOU)]
        scores = {k: getattr(review, k) for k in CRITERIA}
        state["reviews"].append({"submission": sid, "reviewer": YOU, "note": review.note.strip(), "scores": scores})
        return detail(sid)


@app.get("/api/compare")
def compare():
    with lock:
        before, _, _ = rated(PREVIOUS)
        after, _, _ = rated(CURRENT)
    strong = proportion_change(
        sum(r["band"] == "Strong yes" for r in before), len(before),
        sum(r["band"] == "Strong yes" for r in after), len(after),
    )
    measures = [dict(strong, name="Share rated strong yes", unit="share")]
    for key, label in CRITERIA.items():
        change = mean_change([r["criteria"][key] for r in before], [r["criteria"][key] for r in after])
        measures.append(dict(change, name=label, unit="score"))
    return {
        "change": f"Round {CURRENT} asked every participant to write why their project matters before starting.",
        "before": PREVIOUS, "after": CURRENT, "measures": measures,
    }


def problem_view(problem, rows):
    mine = [r for r in rows if r["problem"] == problem["id"]]
    missing = [label for key, label in CHECKS.items() if not problem[key].strip()]
    return dict(problem, missing=missing, ready=not missing, submissions=len(mine),
                strong=sum(r["band"] == "Strong yes" for r in mine))


@app.get("/api/problems")
def problems():
    with lock:
        rows, _, _ = rated(CURRENT)
        return [problem_view(p, rows) for p in state["problems"]]


@app.put("/api/problems/{pid}")
def edit_problem(pid: str, body: Problem):
    with lock:
        problem = next((p for p in state["problems"] if p["id"] == pid), None)
        if problem is None:
            raise HTTPException(404, "No such problem")
        problem.update(body.model_dump())
        rows, _, _ = rated(CURRENT)
        return problem_view(problem, rows)


@app.post("/api/reset")
def reset():
    with lock:
        state.clear()
        state.update(sample())
    return {"status": "reset"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
