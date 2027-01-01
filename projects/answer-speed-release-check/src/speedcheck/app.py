"""One action: run the forty prepared questions as they are today and with one change."""

import json
from pathlib import Path
from statistics import median
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from speedcheck.filings import COMPANIES
from speedcheck.note import release_note
from speedcheck.pipeline import CHANGES, SOURCES, run_many
from speedcheck.questions import BY_ID, KINDS, QUESTIONS
from speedcheck.scoring import check
from speedcheck.verdict import ALLOWED_LOSS, compare, decide

HERE = Path(__file__).parent
STATIC = HERE / "static"
RECORDINGS = json.loads((HERE / "data" / "recordings.json").read_text())
CALLS = {question.id: {key.split("/")[1]: call for key, call in RECORDINGS["calls"].items()
                       if key.split("/")[0] == question.id} for question in QUESTIONS}
SOURCE_LIMIT_S = 4.0
FASTER_BY_S = 0.1

app = FastAPI(title="Answer speed release check")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Measure(BaseModel):
    question: Literal[tuple(BY_ID)]
    change: Literal[tuple(CHANGES)]
    source: Literal[tuple(SOURCES)] = "ok"


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, round(share * len(ordered) + 0.5) - 1)]


def totals(runs: list[dict], checks: list) -> dict:
    first, end = [r["first_word_s"] for r in runs], [r["end_s"] for r in runs]
    return {
        "right": sum(c.right for c in checks),
        "missing": sum(r["missing"] for r in runs),
        "first_word_s": round(median(first), 2), "first_word_p95_s": round(percentile(first, 0.95), 2),
        "end_s": round(median(end), 2), "end_p95_s": round(percentile(end, 0.95), 2),
    }


def shown(question_id: str, run: dict, checked) -> dict:
    calls = CALLS[question_id]
    steps = [step | {key: calls[step["call"]][key] for key in ("model", "tokens_in", "tokens_out", "text")}
             for step in run["steps"]]
    for step in steps:
        if step["status"] != "ok":
            step.update(text="", tokens_out=0)
    return {key: run[key] for key in ("first_word_s", "end_s", "answer", "missing")} | {
        "steps": steps, "checked": {"right": checked.right, "figures": checked.figures,
                                    "invented": checked.invented, "missing": checked.missing}}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/api/options")
def options():
    return {
        "questions": [{"id": q.id, "number": int(q.id[1:]), "company": COMPANIES[q.company]["name"], "text": q.text,
                       "kind": KINDS[q.kind]} for q in QUESTIONS],
        "changes": CHANGES, "sources": SOURCES, "limit_s": SOURCE_LIMIT_S, "allowed_loss": ALLOWED_LOSS,
        "recorded": RECORDINGS["recorded"], "calls": len(RECORDINGS["calls"]),
        "filings": {c["name"]: {"rows": c["rows"], "notes": c["notes"]} for c in COMPANIES.values()},
    }


@app.post("/api/measure")
def measure(body: Measure):
    changes = (None, body.change)
    runs = run_many([(CALLS[q.id], change) for change in changes for q in QUESTIONS], body.source, SOURCE_LIMIT_S)
    before, after = runs[:len(QUESTIONS)], runs[len(QUESTIONS):]
    checked_before = [check(q, r["answer"]) for q, r in zip(QUESTIONS, before)]
    checked_after = [check(q, r["answer"]) for q, r in zip(QUESTIONS, after)]
    right_before, right_after = [c.right for c in checked_before], [c.right for c in checked_after]
    summary = {"before": totals(before, checked_before), "after": totals(after, checked_after)}

    worse, new_invented = [], 0
    for q, run, b, a in zip(QUESTIONS, after, checked_before, checked_after):
        added = bool(a.invented) and not b.invented
        new_invented += added
        if (b.right and not a.right) or added:
            why = (f"states {', '.join(a.invented)}, which code cannot find in the filing" if a.invented
                   else "the notes did not answer in time" if run["missing"]
                   else "gives no firm answer" if "a firm answer" in a.missing
                   else f"lacks: {', '.join(a.missing)}")
            worse.append({"id": q.id, "number": int(q.id[1:]), "text": q.text, "why": why})

    difference = compare(right_before, right_after)
    faster = any(summary["after"][key] < summary["before"][key] - FASTER_BY_S for key in ("first_word_s", "end_s"))
    verdict = decide(difference["low"], new_invented, faster) | {"decided": body.source != "down"}
    if not verdict["decided"]:
        verdict |= {"release": False, "reason": f"the notes source stays down, so even today only {sum(right_before)} of "
                    "40 answers are right. Decide with a run where the source answers"}
    index = [q.id for q in QUESTIONS].index(body.question)
    return {
        "example": {"before": shown(body.question, before[index], checked_before[index]),
                    "after": shown(body.question, after[index], checked_after[index])},
        "totals": summary, "compare": difference, "verdict": verdict, "worse": worse,
        "note": verdict["decided"] and release_note({"release": verdict["release"], "reason": verdict["reason"],
                              "right_before": summary["before"]["right"], "right_after": summary["after"]["right"],
                              "worse": [str(item["number"]) for item in worse]}),
    }
