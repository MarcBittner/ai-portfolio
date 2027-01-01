"""The web service. It keeps nothing: every request carries the map, and a visitor's file if there is one."""
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import draft, sample
from .live import run_live
from .missed import find
from .model import PERSON, Answer, Map, MapError, Settings
from .replay import check_map, route, run
from .sheet import markdown
from .tickets import DataError, Dataset, Ticket, answer_names, mask, open_csv, starting_map

MAX_BODY = 3_000_000
STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Closed-ticket replay", docs_url=None, redoc_url=None, openapi_url=None)


class BodyLimit:
    """Counts the bytes as they come in, so a missing or false length header does not help."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.inner(scope, receive, send)
        chunks, size, more = [], 0, scope["method"] in ("POST", "PUT", "PATCH")
        while more:
            part = await receive()
            if part["type"] != "http.request":
                return None
            size += len(part.get("body", b""))
            if size > MAX_BODY:
                text = f"That is too large. The limit is {MAX_BODY // 1_000_000} MB."
                return await JSONResponse({"detail": text}, 413)(scope, receive, send)
            chunks.append(part.get("body", b""))
            more = part.get("more_body", False)
        body, given = b"".join(chunks), False

        async def replay():
            nonlocal given
            if given or scope["method"] not in ("POST", "PUT", "PATCH"):
                return await receive()
            given = True
            return {"type": "http.request", "body": body, "more_body": False}
        return await self.inner(scope, replay, send)


app.add_middleware(BodyLimit)


class Data(BaseModel):
    kind: Literal["sample", "own"] = "sample"
    with_live: bool = False
    csv: str = ""
    arrival: list[str] = Field(default_factory=list, max_length=40)


class Work(BaseModel):
    data: Data
    map: Map
    answers: list[Answer] = Field(max_length=80)
    settings: Settings = Settings()

    def dataset(self) -> Dataset:
        if self.data.kind == "sample":
            return sample.dataset(self.data.with_live)
        return open_csv(self.data.csv, self.data.arrival)


class Try(Work):
    message: str = Field(min_length=1, max_length=4000)
    fields: dict[str, str] = Field(default_factory=dict, max_length=40)


class Upload(BaseModel):
    csv: str
    arrival: list[str] | None = None


@app.exception_handler(MapError)
@app.exception_handler(DataError)
def refused(_: Request, e: Exception):
    return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(RequestValidationError)
def not_valid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    if first["type"] == "json_invalid":
        return JSONResponse({"detail": "The request is not valid JSON."}, 422)
    where = " ".join(str(x).replace("_", " ") for x in first["loc"] if x != "body")
    return JSONResponse({"detail": f"{where or 'The request'}: {first['msg']}."}, 422)


@app.exception_handler(Exception)
def broken(_: Request, __: Exception):
    return JSONResponse({"detail": "Something went wrong here. Your map is still on this page; try again."}, 500)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def get_sample():
    return {"map": sample.MAP, "answers": sample.ANSWERS, "settings": Settings(), "examples": sample.EXAMPLES,
            "fields": _values(sample.dataset(True)), "after_reply": sample.AFTER, "tickets": len(sample.closed()),
            "live_tickets": len(sample.live())}


@app.get("/api/sample-tickets")
def sample_tickets():
    return {"csv": sample.as_csv(sample.closed())}


@app.get("/api/bot-example")
def bot_example():
    return {"csv": sample.bot_example()}


@app.post("/api/open")
def open_own(u: Upload):
    d = open_csv(u.csv, u.arrival)
    return {"arrival": d.fields, "after_reply": d.after_reply, "map": starting_map(d), "settings": Settings(),
            "answers": [Answer(name=n) for n in answer_names(d)], "fields": _values(d), "tickets": len(d.tickets),
            "skipped": d.skipped, "dated": d.dated, "timed": d.timed}


@app.post("/api/replay")
def replay(w: Work):
    return run(w.dataset(), w.map, w.answers, w.settings)


@app.post("/api/missed")
def missed(w: Work):
    return find(w.dataset(), w.map, w.answers, w.settings)


@app.post("/api/live")
def live(w: Work):
    if w.data.kind == "sample":
        return run_live(sample.dataset(), list(sample.live()), w.map, w.answers, w.settings)
    d = w.dataset()
    cut = d.tickets[-1].day - (d.tickets[-1].day - d.tickets[0].day) // 4
    before, after = [t for t in d.tickets if t.day < cut], [t for t in d.tickets if t.day >= cut]
    if not before:
        raise HTTPException(422, "All tickets have the same date, so there is no later part to run.")
    closed = Dataset(before, d.fields, d.after_reply, 0, d.dated, d.timed)
    return run_live(closed, after, w.map, w.answers, w.settings)


@app.post("/api/sheet")
def sheet(w: Work):
    return {"markdown": markdown(w.map, run(w.dataset(), w.map, w.answers, w.settings), w.settings)}


@app.post("/api/try")
def try_ticket(w: Try):
    d = w.dataset()
    check_map(w.map, w.answers, d)
    if not w.message.strip():
        raise HTTPException(422, "The message is empty. Write what the customer said.")
    t = Ticket("yours", 0, w.message, "", fields=w.fields)
    masked, found = mask(w.message)
    step = route(w.map, t)
    out = {"masked": masked, "found": found, "step": None, "mode": "person", "draft": None,
           "reason": "No step of the map fits this ticket.", "model": {"allowed": False, "why": "No draft is needed."}}
    if step is None:
        return out
    path = next(p for p in run(d, w.map, w.answers, w.settings)["paths"] if p["id"] == step.id)
    out |= {"step": {"id": step.id, "when": step.say(), "exception": step.exception_of is not None,
                     "answer": step.answer}, "mode": path["mode"], "reason": path["reason"]}
    if hit := draft.SENSITIVE.search(w.message):
        return out | {"mode": "person", "reason": "The message mentions sensitive data, so a person answers it.",
                      "model": {"allowed": False, "why": f'The message says "{hit[0].lower()}". Such tickets are kept from the model.'}}
    if path["mode"] == "person" or step.answer == PERSON:
        return out | {"model": {"allowed": False, "why": "A person answers this ticket, so no model reads it."}}
    if step.answer not in sample.APPROVED:
        return out | {"model": {"allowed": False, "why": "There is no approved text for this answer, so nothing is drafted."}}
    return out | {"draft": draft.write(step.answer, masked),
                  "model": {"allowed": True, "why": "", "sent": draft.prompt_for(step.answer, masked)}}


def _values(d: Dataset) -> dict[str, list[str]]:
    """The values a reader can choose from, for each field known when the ticket arrives."""
    out = {}
    for f in d.fields:
        values = sorted({t.fields.get(f, "") for t in d.tickets})
        out[f] = values if len(values) <= 60 else []
    return out


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


class Fresh(StaticFiles):
    def file_response(self, *args, **kwargs):
        r = super().file_response(*args, **kwargs)
        r.headers["Cache-Control"] = "no-cache"
        return r


app.mount("/static", Fresh(directory=STATIC), name="static")
