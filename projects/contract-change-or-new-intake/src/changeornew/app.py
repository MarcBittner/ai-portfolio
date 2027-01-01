"""The showcase page and its few routes. The server keeps nothing about a visitor."""

import datetime as dt
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .score import count
from .world import AGREEMENTS, BY_ID, CHANGE_QUESTION, CHOICES, ROOT, RULES, World, rules_with, run

STATIC = Path(__file__).parent / "static"
PREPARED = {
    "1": "40 more lab samples",
    "2": "The same, after the colleague answered",
    "3": "Extra pallet runs",
    "4": "Two more user seats",
    "5": "One more survey round",
    "6": "Confidentiality agreement first",
    "7": "A doctor’s talk",
    "8": "A new kind of work for the lab",
}
FIRST_CHOICE = next(row["then"] for row in RULES if row["when"] == CHANGE_QUESTION)

app = FastAPI(title="Change the agreement, or write a new one", docs_url=None, redoc_url=None, openapi_url=None)


class Read(BaseModel):
    case: str = Field(max_length=3)
    rule: str = Field(max_length=100)
    company: str = Field(default="", max_length=80)
    status: str = Field(default="", pattern="^(|sending|opened|needs a person)$")
    workflow: str = Field(default="", pattern=r"^(|WF-\d{4})$")
    confirmed: bool = False


def long_date(value):
    day = dt.date.fromisoformat(value)
    return f"{day.day} {day:%B %Y}"


def shown(fact, form_field):
    """One line of the form in words: the answer and where it came from."""
    value, source, words = fact["value"], "", ""
    if not value:
        return {"label": form_field["displayName"], "value": "", "source": "Not in the request. Asked below.",
                "words": "", "state": "missing"}
    state = "ok"
    if form_field["type"] == "monetaryAmount":
        value = f"USD {float(value):,.0f}"
    elif form_field["type"] == "date":
        value = long_date(value)
    if fact["from"] == "request":
        source, words = "The request", fact["quote"] or ""
        if fact["check"] == "confirm":
            source, state = "The request, but the rule cannot read it surely. Please confirm", "confirm"
    elif fact["from"] == "earlier agreement":
        source, state = "The earlier agreement. Please confirm", "confirm"
    else:
        source = "The contract list"
        words = fact["quote"] or ""
    return {"label": form_field["displayName"], "value": value, "source": source, "words": words, "state": state}


def view(world, done, confirmed):
    result, end = done["result"], done["end"]
    row = world.row
    out = {"row": {"status": row["Status"], "workflow": row["IroncladWorkflowId"]}, "sent": world.sent,
           "stopped": "", "fields": [], "lawyer": [], "notes": [], "companies": [], "set_aside": [],
           "headline": "", "reply": "", "open": "", "can_open": False, "why_not": "", "opened": ""}
    if result is None:
        if row["IroncladWorkflowId"]:
            out["headline"] = f"Already opened as {row['IroncladWorkflowId']}. Nothing was sent again."
            out["opened"] = row["IroncladWorkflowId"]
        else:
            out["headline"] = "This request went to a person"
            out["stopped"] = end["message"] or row["Reason"]
        out["why_not"] = "There is nothing to send."
        return out
    form = world.forms.get(result["template"] or "", {}).get("schema", {})
    out.update(
        open=result["open"], headline=result["headline"], reply=result["reply"], lawyer=result["lawyer"],
        notes=result["notes"],
        companies=result["companies"] if result["open"] == "choose" else [],
        set_aside=[fact["quote"] for fact in result["set_aside"]],
        fields=[shown(fact, form[fact["key"]]) for fact in result["form"] or []],
    )
    missing = sum(field["state"] == "missing" for field in out["fields"])
    if row["Status"] == "needs a person":
        out["stopped"] = row["Reason"]
        out["why_not"] = "A person has this one now."
    elif row["IroncladWorkflowId"]:
        out["opened"] = row["IroncladWorkflowId"]
    elif not out["fields"]:
        out["why_not"] = "No request form is filled for this one."
    elif missing:
        out["why_not"] = f"{missing} {'answer is' if missing == 1 else 'answers are'} still missing."
    else:
        out["can_open"] = True
        if not confirmed:
            out["why_not"] = "Tick the box first: you have read the form."
    return out


def checked(body):
    known = {"", *(row["company"] for row in AGREEMENTS)}
    if body.case not in PREPARED or body.rule not in CHOICES or body.company not in known:
        raise HTTPException(422, "That request, rule or company is not on the list.")
    return BY_ID[body.case]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/start")
def start():
    return {
        "requests": [{"id": i, "title": title, "from": BY_ID[i]["from"].replace("-", " "), "text": BY_ID[i]["text"]}
                     for i, title in PREPARED.items()],
        "question": CHANGE_QUESTION, "choices": list(CHOICES), "first_choice": FIRST_CHOICE,
    }


@app.post("/api/read")
def read(body: Read):
    case = checked(body)
    world = World(case, rules_with(body.rule), company=body.company, status=body.status, workflow=body.workflow)
    return view(world, run(world), body.confirmed) | {"counts": count(body.rule)}


@app.post("/api/open")
def open_it(body: Read):
    case = checked(body)
    if not body.confirmed:
        raise HTTPException(409, "The person in Legal has not confirmed the form.")
    world = World(case, rules_with(body.rule), company=body.company, status=body.status,
                  workflow=body.workflow, approval="Approve")
    done = run(world)
    out = view(world, done, True)
    if not out["opened"] and not out["stopped"]:
        raise HTTPException(409, out["why_not"] or "This request cannot be opened yet.")
    return out


@app.get("/files/{name}")
def download(name: str):
    if name not in ("intake-flow.json", "rules.csv"):
        raise HTTPException(404, "No such file.")
    return FileResponse(ROOT / "flow" / name, filename=name)


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
