import csv
import io
import secrets
import threading
from collections import OrderedDict
from datetime import UTC, datetime
from pathlib import Path

from fastapi import Cookie, FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import corpus, draws, facts, reader, statement, wordings

STATIC = Path(__file__).resolve().parent / "static"
MAX_DRAWS = 40
MAX_VISITORS = 300

app = FastAPI(title="AI review instruction check", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

visitors: OrderedDict[str, list] = OrderedDict()
lock = threading.Lock()


def history(response, visitor):
    with lock:
        if not visitor or visitor not in visitors:
            visitor = secrets.token_urlsafe(16)
            visitors[visitor] = []
            response.set_cookie("visitor", visitor, httponly=True, samesite="lax")
        visitors.move_to_end(visitor)
        while len(visitors) > MAX_VISITORS:
            visitors.popitem(last=False)
        return visitors[visitor]


def shown(record):
    keys = ("no", "date", "seed", "size", "wording", "version", "stopped", "answer", "reasons",
            "lines", "advice_line", "found", "wrong_pc", "sizes", "counts")
    data = corpus.load()

    def row(no):
        return {"no": no, "subject": data.mails[no]["subject"]}

    return {**{k: record[k] for k in keys},
            "missed": [row(n) for n in record["missed"]],
            "wrong": [row(n) for n in record["wrong"]],
            "advice": [row(n) for n in record["advice_through"]]}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/start")
def start(response: Response, visitor: str | None = Cookie(None)):
    data = corpus.load()
    mine = history(response, visitor)
    return {
        "mails": len(data.mails),
        "agreed": draws.AGREED,
        "wordings": [{"key": k, **w} for k, w in wordings.WORDINGS.items()],
        "places": [{"key": k, "name": p["name"]} for k, p in statement.PLACES.items()],
        "recorded": {k: data.record[k] for k in ("recorded_on", "model")},
        "facts": facts.measured(),
        "max_draws": MAX_DRAWS,
        "made": len(mine),
        "draws": [shown(d) for d in mine if not d["archived"]],
    }


class Wish(BaseModel):
    wording: str


@app.post("/api/draw")
def make_draw(wish: Wish, response: Response, visitor: str | None = Cookie(None)):
    if wish.wording not in wordings.WORDINGS:
        raise HTTPException(422, "There is no such wording.")
    mine = history(response, visitor)
    if len(mine) >= MAX_DRAWS:
        raise HTTPException(409, f"This demo keeps at most {MAX_DRAWS} draws for one visitor.")
    record = draws.check(corpus.load(), wish.wording, secrets.randbelow(10**6))
    record |= {"date": datetime.now(UTC).date().isoformat(), "archived": False}
    with lock:
        record["no"] = len(mine) + 1
        mine.append(record)
    return shown(record)


def find(mine, number):
    if not 1 <= number <= len(mine):
        raise HTTPException(409, "Make a draw first.")
    return mine[number - 1]


@app.get("/api/draw/{number}/mail/{mail}")
def open_mail(number: int, mail: int, response: Response, visitor: str | None = Cookie(None)):
    record = find(history(response, visitor), number)
    if mail not in record["sample"]:
        raise HTTPException(409, "That mail was not in this draw.")
    return one_mail(record["wording"], mail)


def one_mail(wording, no):
    data = corpus.load()
    a = data.answer(wording, no)
    truth = reader.read([no])[no]
    return {"mail": data.mails[no],
            "ai": a and {k: a[k] for k in ("relevant", "advice", "why", "words")},
            "lawyer": {"relevant": truth.rel, "advice": truth.advice, "why": truth.reason}}


@app.get("/api/hard")
def hard(wording: str):
    if wording not in wordings.WORDINGS:
        raise HTTPException(422, "There is no such wording.")
    data = corpus.load()
    out = []
    for no, truth in reader.read(list(data.mails)).items():
        if truth.trap:
            a = data.answer(wording, no)
            right = bool(a) and a["relevant"] == truth.rel and a["advice"] == truth.advice
            out.append({"no": no, "kind": truth.trap, "right": right, **one_mail(wording, no)})
    return out


@app.post("/api/reset")
def reset(response: Response, visitor: str | None = Cookie(None)):
    # The draws leave the screen and stay on the statement: a reset is no way to drop a stopped one.
    for record in history(response, visitor):
        record["archived"] = True
    return {"ok": True}


def blocks_for(mine, place):
    if place not in statement.PLACES:
        raise HTTPException(422, "There is no such place.")
    if not any(not d["archived"] for d in mine):
        raise HTTPException(409, "Make a draw first.")
    data = corpus.load()
    return statement.build(mine, place, data.record, len(data.mails))


@app.get("/api/statement")
def read_statement(place: str, response: Response, visitor: str | None = Cookie(None)):
    return {"blocks": blocks_for(history(response, visitor), place)}


def download(content, name, media):
    return Response(content, media_type=media,
                    headers={"content-disposition": f'attachment; filename="{name}"'})


@app.get("/api/statement.docx")
def statement_docx(place: str, visitor: str | None = Cookie(None)):
    mine = visitors.get(visitor or "", [])
    return download(statement.docx(blocks_for(mine, place)), "statement.docx",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document")


@app.get("/api/sample.csv")
def sample_csv(draw: int, visitor: str | None = Cookie(None)):
    record = find(visitors.get(visitor or "", []), draw)
    data = corpus.load()
    read = reader.read(record["sample"])
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["mail number", "part", "AI marked relevant", "AI marked legal advice",
                     "reader: relevant", "reader: legal advice"])
    words = {True: "yes", False: "no"}
    for no in record["sample"]:
        a = data.answer(record["wording"], no)
        writer.writerow([no, record["part_of"][no],
                         words[a["relevant"]] if a else "no answer",
                         words[a["advice"]] if a else "no answer",
                         words[read[no].rel], words[read[no].advice]])
    return download(out.getvalue(), f"draw-{draw}.csv", "text/csv")
