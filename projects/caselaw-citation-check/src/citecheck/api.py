import time
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import check, draft, evals, ingest
from .search import Index

app = FastAPI(title="Caselaw citation check")
STATIC = Path(__file__).parent / "static"
PLANTED_QUESTION = "How much notice must a landlord give to end a monthly tenancy in Kenya?"
PLANTED = """\
A landlord may end a monthly tenancy by giving 30 days written notice. {KE Tenancy Act 2019 s.12}
The landlord may lock the premises without a court order. {KE Tenancy Act 2019 s.13}
A deposit must not exceed three months rent. {KE Tenancy Act 2019 s.18}
The High Court confirmed that notice may be given by text message. {[2025] KE-HC 88 [4]}
A landlord must give at least one month written notice. {MW Rent Act 2016 s.20}
A deposit must be refunded within 14 days after the tenancy ends. {KE Tenancy Act 2019 s.18}"""


@lru_cache
def index(week: bool) -> Index:
    return Index(ingest.load(week)[0])


class Ask(BaseModel):
    question: str = Field(max_length=300)
    week: bool = False
    jurisdiction: str = ""


class Draft(BaseModel):
    text: str = Field(max_length=4000)
    question: str = Field(default="", max_length=300)
    week: bool = False


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.post("/api/ingest")
def run_ingest():
    passages, rows = ingest.load(True)
    updates = []
    for row in rows:
        if row["status"].startswith("added"):
            first = next(p for p in passages.values() if p.cite == row["citation"])
            summary = f"{first.text} {{{first.id}}}"
            verdict = check.judge(summary, passages)
            updates.append({"jurisdiction": first.juris, "title": first.title, "date": first.date,
                            "summary": first.text, "cite": first.id, "ok": verdict["ok"]})
    return {"files": rows, "updates": updates,
            "replaced": [{"id": p.id, "by": p.repealed_by} for p in passages.values() if p.repealed_by]}


@app.post("/api/load-test")
def load_test():
    raws = ingest.load_test()
    started = time.perf_counter()
    passages: dict = {}
    rows = ingest.run(raws, passages, {})
    seconds = time.perf_counter() - started
    count = {s: sum(r["status"] == s for r in rows) for s in ("added", "duplicate", "held for review")}
    return {"files": len(raws), "seconds": round(seconds, 3), **count}


@app.post("/api/research")
def research(ask: Ask, request: Request):
    idx = index(ask.week)
    hits = idx.search(ask.question, "legal", ask.jurisdiction)
    written = draft.draft(ask.question, hits, request.client.host if request.client else "")
    return {"passages": hits, **written, "checks": check.check(written["text"], idx.passages, ask.question)
            if written["text"] else []}


@app.get("/api/planted")
def planted():
    return {"question": PLANTED_QUESTION, "text": PLANTED}


@app.post("/api/check")
def check_draft(d: Draft):
    return {"checks": check.check(d.text, index(d.week).passages, d.question)}


@app.get("/api/evals")
def run_evals():
    return evals.report(index(True))
