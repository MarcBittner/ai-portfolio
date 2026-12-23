import copy
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import core, data, tickets

WEB = Path(os.environ.get("WEB_DIR") or Path(__file__).resolve().parents[2] / "web")


class State:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.rows = copy.deepcopy(data.ROWS)
        self.mapping = dict(data.SUGGESTED)
        self.checked = False
        self.done: set[str] = set()
        self.tickets = tickets.build()
        self.resolved: dict[str, str] = {}
        self.articles = copy.deepcopy(data.ARTICLES)
        self.published: set[str] = set()


state = State()
app = FastAPI(title="Crew time go-live desk")

MANUAL_STEPS = {"payroll": "Test payroll matched to the client's last pay run", "training": "Foremen trained to clock in"}


class Mapping(BaseModel):
    mapping: dict[str, str]


class Fix(BaseModel):
    row: int
    column: int
    value: str


class Step(BaseModel):
    step: str


class Choice(BaseModel):
    option: str


class Question(BaseModel):
    question: str


def view() -> dict:
    issues = core.check_import(state.mapping, state.rows) if state.checked else None
    clean = state.checked and not issues
    steps = [{"id": "data", "label": "Employee data imported with no errors", "done": clean, "manual": False}]
    steps += [{"id": k, "label": v, "done": k in state.done and clean, "manual": True} for k, v in MANUAL_STEPS.items()]
    return {
        "columns": data.SHEET_COLUMNS,
        "fields": data.FIELDS,
        "mapping": state.mapping,
        "rows": state.rows,
        "issues": issues,
        "steps": steps,
        "ready": all(s["done"] for s in steps),
        "tickets": [
            {**t, "resolved": state.resolved.get(t["id"]), "published": t["id"] in state.published}
            for t in state.tickets
        ],
        "articles": [a["title"] for a in state.articles],
        "feedback": [t["feedback"] for t in state.tickets if t["id"] in state.resolved],
    }


def find(ticket_id: str) -> dict:
    for t in state.tickets:
        if t["id"] == ticket_id:
            return t
    raise HTTPException(404, "No such ticket")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/state")
def get_state() -> dict:
    return view()


@app.post("/api/reset")
def reset() -> dict:
    state.reset()
    return view()


@app.post("/api/check")
def check(body: Mapping) -> dict:
    if set(body.mapping) - set(data.SHEET_COLUMNS) or set(body.mapping.values()) - set(data.FIELDS) - {""}:
        raise HTTPException(422, "Unknown column or field")
    state.mapping = body.mapping
    state.checked = True
    return view()


@app.post("/api/fix")
def fix(body: Fix) -> dict:
    if not (0 <= body.row < len(state.rows) and 0 <= body.column < len(data.SHEET_COLUMNS)):
        raise HTTPException(422, "No such cell")
    state.rows[body.row][body.column] = body.value[:60]
    return view()


@app.post("/api/step")
def step(body: Step) -> dict:
    if body.step not in MANUAL_STEPS:
        raise HTTPException(422, "No such step")
    if not view()["steps"][0]["done"]:
        raise HTTPException(409, "Import the employee data with no errors first")
    state.done.add(body.step)
    return view()


@app.post("/api/tickets/{ticket_id}/resolve")
def resolve(ticket_id: str, body: Choice) -> dict:
    ticket = find(ticket_id)
    option = next((o for o in ticket["options"] if o["id"] == body.option), None)
    if not option:
        raise HTTPException(422, "No such option")
    state.resolved[ticket_id] = option["label"]
    return view()


@app.post("/api/tickets/{ticket_id}/publish")
def publish(ticket_id: str) -> dict:
    ticket = find(ticket_id)
    if ticket_id not in state.resolved:
        raise HTTPException(409, "Resolve the ticket before publishing an article")
    if ticket_id not in state.published:
        state.published.add(ticket_id)
        state.articles.append(ticket["article"])
    return view()


@app.post("/api/ask")
def ask(body: Question) -> dict:
    hit = core.answer(body.question[:300], state.articles)
    return {"article": hit and {"title": hit["title"], "body": hit["body"]}}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
