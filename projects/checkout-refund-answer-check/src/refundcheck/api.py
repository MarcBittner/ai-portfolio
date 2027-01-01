import asyncio
from contextlib import asynccontextmanager
from importlib import resources

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .count import RUNS, count, totals
from .orders import ORDERS, day, gaps, terms_of
from .pipeline import QUESTIONS, answer
from .terms import WORDINGS, illness_sentence

# The eight buyers the page offers; all are among the 96 counted questions.
PREPARED = ("T01", "T08", "T12", "K07", "T05", "T18", "T23", "T29")
START_WORDING = "short"

_counts: dict[str, dict] = {}
_lock = asyncio.Lock()


def buyer(question_id: str) -> dict:
    q = QUESTIONS[question_id]
    order = ORDERS[q["order"]]
    version = terms_of(order)
    return {
        "id": question_id,
        "question": q["question"],
        "item": order["item"],
        "event": order["event"],
        "country": order["country"],
        "bought": day(order["bought"]),
        "asked": day(order["asked"]),
        "terms": version.label,
        "currency": order["currency"],
        "price": order["price"] + order["fee"],
        "protection_price": round(order["price"] * 0.08),
        "people": order["named"],
        "wordings": [{"id": w, "name": name, "text": illness_sentence(version.set_id, w).text.format(**gaps(order))}
                     for w, name in WORDINGS.items()],
    }


async def counted(wording: str) -> dict:
    async with _lock:
        if wording not in _counts:
            _counts[wording] = await count(wording)
    return _counts[wording]


@asynccontextmanager
async def warm(_: FastAPI):
    # Counted once at start, so a visitor's first press does not wait for 864 runs.
    tasks = [asyncio.create_task(counted(wording)) for wording in WORDINGS]
    yield
    for task in tasks:
        task.cancel()


app = FastAPI(title="Refund answer check", lifespan=warm)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {"buyers": [buyer(q) for q in PREPARED], "chosen": PREPARED[0], "wording": START_WORDING}


class Ask(BaseModel):
    question_id: str = Field(max_length=8)
    wording: str = Field(max_length=16)
    before: str = Field(default=START_WORDING, max_length=16)  # the sentence the visitor answered with last


@app.post("/api/answer")
async def ask(body: Ask):
    if body.question_id not in PREPARED or not {body.wording, body.before} <= set(WORDINGS):
        return HTMLResponse("Choose one of the prepared buyers and sentences.", status_code=422)
    records = [await answer(body.question_id, body.wording, run) for run in RUNS]
    stopped = [r for r in records if r["decision"] == "person"]
    shown = stopped[0] if stopped else records[0]
    now, before = await counted(body.wording), await counted(body.before)
    changed = [
        {"question": QUESTIONS[qid]["question"], "terms": terms_of(ORDERS[QUESTIONS[qid]["order"]]).label,
         "kind": kind, "now": now[qid][kind]}
        for qid in QUESTIONS for kind in ("too_much", "good_stopped") if now[qid][kind] != before[qid][kind]
    ]
    return {
        "record": shown,
        "runs_stopped": len(stopped),
        "runs": len(records),
        "score": {"questions": len(QUESTIONS), "compared": body.before != body.wording, "now": totals(now), "before": totals(before), "changed": changed},
    }


@app.get("/", response_class=HTMLResponse)
def page():
    return resources.files("refundcheck").joinpath("web/index.html").read_text()
