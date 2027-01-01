"""One page: pick a folder of made-up papers, read what is likely owed, correct a fact."""

import io
import json
import os
import re
import threading
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

from claimtrace import extract
from claimtrace.check import Fact, same_purchase, verify
from claimtrace.letter import draft
from claimtrace.pages import Page, read_pdf
from claimtrace.rules import FIELDS, LABELS, RULES, TYPES, Claim, cents, day_text, decide, money
from claimtrace.store import Store

DATA = Path(__file__).parent / "data"
FOLDERS = {c["id"]: c for c in json.loads((DATA / "cases" / "index.json").read_text())}
_pages: dict[str, list[tuple[str, Page]]] = {}
_reading = threading.Lock()


def pages_of(case_id: str) -> list[tuple[str, Page]]:
    with _reading:
        if case_id not in _pages:
            case = FOLDERS[case_id]
            _pages[case_id] = [(paper["title"], page) for paper in case["papers"]
                               for page in read_pdf((DATA / "cases" / case_id / paper["file"]).read_bytes())]
        return _pages[case_id]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.store = Store()
    threading.Thread(target=lambda: [pages_of(c) for c in FOLDERS], daemon=True).start()
    yield


app = FastAPI(title="Money owed, from papers to claim", lifespan=lifespan)


def _folder(case_id: str) -> dict:
    if case_id not in FOLDERS:
        raise HTTPException(404, "There is no such folder.")
    return FOLDERS[case_id]


def _visitor(value: str | None) -> str:
    if not value or not re.fullmatch(r"[A-Za-z0-9-]{8,64}", value):
        raise HTTPException(400, "This change needs a visitor id. Reload the page.")
    return value


def _display(name: str, value: str | None) -> str:
    if value is None:
        return "not known"
    if TYPES[name] == "money":
        return money(cents(value))
    if TYPES[name] == "date":
        return day_text(date.fromisoformat(value))
    return value.capitalize()


def _state(case: dict, visitor: str | None) -> tuple[dict[str, Fact], Claim, list[dict], str]:
    pages = [page for _, page in pages_of(case["id"])]
    answer, source = extract.answer_for(case["id"], case["kind"], pages)
    facts = verify(case["kind"], answer, pages)
    log = app.state.store.changes(visitor, case["id"]) if visitor else []
    latest = {row["field"]: row for row in log}

    def apply(name: str) -> None:
        if row := latest.get(name):
            facts[name].value, facts[name].state, facts[name].why = row["new"], row["action"], ""

    for name in facts:
        apply(name)
    if case["kind"] == "card":
        facts["same_purchase"] = same_purchase(facts["charge_first"], facts["charge_second"])
        apply("same_purchase")
    claim = decide(case["kind"], {name: fact.value for name, fact in facts.items()})
    return facts, claim, log, source


def _blocker(claim: Claim) -> str:
    if claim.needs:
        return f"No letter yet: a person has to check {', '.join(LABELS[n].lower() for n in claim.needs)}."
    if claim.status == "check":
        return "No letter yet: a person has to settle the question above."
    if claim.status in ("nothing", "too_late"):
        return "No letter: these rules give nothing to ask for."
    return ""


def _view(case: dict, visitor: str | None) -> dict:
    facts, claim, log, source = _state(case, visitor)
    papers = pages_of(case["id"])
    return {
        "id": case["id"], "title": case["title"], "kind": case["kind"], "source": source,
        "claim": asdict(claim), "queue": claim.needs, "letter_blocker": _blocker(claim),
        "facts": [{
            "field": name, "label": LABELS[name], "type": TYPES[name], "value": fact.value,
            "display": _display(name, fact.value), "state": fact.state, "why": fact.why, "page": fact.page,
            "box": fact.box, "paper": papers[fact.page - 1][0] if fact.page else None,
        } for name, fact in facts.items()],
        "pages": [{"n": n, "paper": title, "how": page.how} for n, (title, page) in enumerate(papers, 1)],
        "rules": [asdict(RULES[r]) for r in claim.rules],
        "log": [{"label": LABELS[r["field"]], "old": _display(r["field"], r["old"]),
                 "new": _display(r["field"], r["new"]), "action": r["action"], "by": r["by"], "at": r["at"]}
                for r in reversed(log)],
    }


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/folders")
def folders() -> list[dict]:
    return [{"id": c["id"], "title": c["title"]} for c in FOLDERS.values()]


@app.get("/api/folders/{case_id}")
def folder(case_id: str, x_visitor: str | None = Header(None)) -> dict:
    return _view(_folder(case_id), x_visitor and _visitor(x_visitor))


class NewValue(BaseModel):
    value: str = Field(max_length=20)


def _clean(kind: str, value: str) -> str:
    value = value.strip().lstrip("$").replace(",", "")
    try:
        if kind == "date" and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) and "2000" <= value[:4] <= "2035":
            return date.fromisoformat(value).isoformat()
        if kind == "money" and re.fullmatch(r"\d{1,6}(\.\d{1,2})?", value):
            whole = cents(value)
            return f"{whole // 100}.{whole % 100:02d}"
        if kind == "yesno" and value in ("yes", "no"):
            return value
    except ValueError:
        pass
    wanted = {"date": "a date from 2000 to 2035", "money": "an amount like 1850.00", "yesno": "yes or no"}[kind]
    raise HTTPException(422, f"Enter {wanted}.")


@app.post("/api/folders/{case_id}/facts/{name}")
def set_fact(case_id: str, name: str, body: NewValue, x_visitor: str | None = Header(None)) -> dict:
    case, visitor = _folder(case_id), _visitor(x_visitor)
    if name not in FIELDS[case["kind"]]:
        raise HTTPException(404, "This folder has no such fact.")
    value = _clean(TYPES[name], body.value)
    fact = _state(case, visitor)[0][name]
    if value != fact.value:
        action = "confirmed" if fact.value is None else "changed"
        if not app.state.store.add(visitor, case_id, name, fact.value, value, action):
            raise HTTPException(409, "Too many changes in this folder. Press Reset sample data.")
    return _view(case, visitor)


@app.post("/api/folders/{case_id}/letter")
def letter(case_id: str, x_visitor: str | None = Header(None)) -> dict:
    case, visitor = _folder(case_id), _visitor(x_visitor)
    facts, claim, _, _ = _state(case, visitor)
    if reason := _blocker(claim):
        raise HTTPException(409, reason)
    return {"text": draft(case["names"], facts, claim)}


@app.post("/api/reset")
def reset(x_visitor: str | None = Header(None)) -> dict:
    app.state.store.reset(_visitor(x_visitor))
    return {"ok": True}


@app.get("/api/folders/{case_id}/pages/{number}.jpg")
def page_image(case_id: str, number: int) -> Response:
    _folder(case_id)
    papers = pages_of(case_id)
    if not 1 <= number <= len(papers):
        raise HTTPException(404, "There is no such page.")
    return Response(papers[number - 1][1].image, media_type="image/jpeg")


@app.get("/api/folders/{case_id}/crop/{name}.jpg")
def crop(case_id: str, name: str) -> Response:
    """The cut-out of the page a person looks at: the line, with some room around it."""
    case = _folder(case_id)
    fact = _state(case, None)[0].get(name)
    if fact is None or fact.box is None:
        raise HTTPException(404, "There is no cut-out for this fact.")
    image = Image.open(io.BytesIO(pages_of(case_id)[fact.page - 1][1].image))
    left, top, right, bottom = fact.box
    area = (max(0, left - 0.03), max(0, top - 0.012), min(1, right + 0.03), min(1, bottom + 0.012))
    out = io.BytesIO()
    image.crop([round(v * s) for v, s in zip(area, image.size * 2)]).save(out, "JPEG", quality=85)
    return Response(out.getvalue(), media_type="image/jpeg")


@app.get("/api/evaluation")
def evaluation() -> dict:
    return json.loads((DATA / "evaluation.json").read_text())


_web = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if _web.is_dir():
    app.mount("/", StaticFiles(directory=_web, html=True), name="web")
