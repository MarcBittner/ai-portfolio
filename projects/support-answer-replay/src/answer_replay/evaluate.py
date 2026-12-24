"""Asks 60 labelled questions through the same path the page and MCP use, on a fresh copy of the sample library."""
import csv
import shutil
import tempfile
import time
from itertools import product
from pathlib import Path

from . import llm, serve, tuned
from .library import DATA
from .service import Service

RESULTS = ("wrong", "declined", "asked first", "right")


def questions(part: str | None = None) -> list[dict]:
    with (DATA / "questions.csv").open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if part in (None, r["part"])]


def one(service: Service, row: dict) -> dict:
    """The caller knows the customer's facts and wish, and says so only when asked."""
    asked = []
    reply = service.ask(row["question"], row["build"])
    while reply.status == "question":
        fact = reply.question.fact
        asked.append(fact)
        wish = row["expected"] if row["expected"] in [c.value for c in reply.question.choices] else serve.UNKNOWN
        answer = wish if fact == serve.TOPIC else row[fact]
        reply = service.ask(row["question"], row["build"], {fact: answer}, reply.conversation_id)
    got = reply.evidence.answer if reply.evidence else "none"
    if got != row["expected"]:
        result = "declined" if got == "none" else "wrong"
    else:
        result = "asked first" if asked else "right"
    return {"id": int(row["id"]), "question": row["question"], "build": row["build"], "expected": row["expected"],
            "got": got, "asked": asked, "result": result}


def count(rows: list[dict]) -> dict:
    return {"questions": len(rows), **{r: sum(x["result"] == r for x in rows) for r in RESULTS},
            "not_covered": sum(x["expected"] == "none" for x in rows),
            "not_covered_declined": sum(x["expected"] == x["got"] == "none" for x in rows)}


def evaluate(chat: llm.Chat | None = None) -> dict:
    folder = Path(tempfile.mkdtemp(prefix="evaluation-"))
    try:
        service = Service(folder, chat)
        started = time.perf_counter()
        rows = [{**one(service, q), "part": q["part"]} for q in questions()]
        elapsed = time.perf_counter() - started
        service.close()
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    parts = {p: [r for r in rows if r["part"] == p] for p in ("test", "tune")}
    return {"elapsed_s": round(elapsed, 2), "test": count(parts["test"]), "tune": count(parts["tune"]),
            "rows": sorted(rows, key=lambda r: (r["part"] != "test", RESULTS.index(r["result"]), r["id"]))}


def tune() -> list[dict]:
    """Every setting on a small grid, judged on the first 30 questions: fewest wrong, then most right."""
    names = ("FLOOR", "MARGIN", "SAME_GOAL", "SHARED_SCREEN")
    before = {n: getattr(tuned, n) for n in names}
    folder = Path(tempfile.mkdtemp(prefix="evaluation-"))
    tried = []
    try:
        service = Service(folder)
        for values in product((3.0, 3.5, 4.0, 4.5, 5.0), (0.7, 0.8, 0.9), (0.9,), (0.3,)):
            for n, v in zip(names, values, strict=True):
                setattr(tuned, n, v)
            tried.append({**dict(zip(names, values, strict=True)),
                          **count([one(service, q) for q in questions("tune")])})
        service.close()
    finally:
        for n, v in before.items():
            setattr(tuned, n, v)
        shutil.rmtree(folder, ignore_errors=True)
    return sorted(tried, key=lambda t: (t["wrong"], t["declined"], t["asked first"]))
