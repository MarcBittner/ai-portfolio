"""One page and the run behind it. Nothing is stored: each request reads the same files."""

import json
from datetime import date
from functools import cache
from pathlib import Path

from fastapi import FastAPI, Query, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import check, evidence, files, timing

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Forgotten app leaver check", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

Level = Query(1, ge=1, le=3)


@cache
def bundle() -> files.Bundle:
    return files.load(files.DATA)


def day(value: date) -> str:
    return f"{value:%b} {value.day}, {value.year}"


def moment(value, office: str) -> str:
    here = timing.local(value, office)
    return f"{day(here)}, {here.hour % 12 or 12}:{here:%M %p}"


def _hours(hours: float) -> str:
    size = abs(hours)
    text = f"{size:.0f}" if size >= 10 else f"{size:.1f}"
    return f"{text} hour{'' if text == '1.0' else 's'}"


def _finding(f: dict, person: dict) -> dict:
    office, last_day = person["office"], date.fromisoformat(person["last_day"])
    if f["result"] == "open":
        when = f"open for {f['days_open']} days"
    elif f["hours"] is None:
        when = "closed, time not proven" if f["result"] == "time not proven" else "may still be open"
    elif f["hours"] > 0:
        when = f"closed {_hours(f['hours'])} after midnight"
    else:
        when = f"closed {_hours(f['hours'])} before midnight"
    used = "the list does not say"
    if f["seen"]:
        used = moment(f["seen"], office)
        after = (timing.local(f["seen"], office).date() - last_day).days
        if after > 0:
            used += f" ({after} day{'s' if after != 1 else ''} after the last day)"
    price = f.get("price")
    return {
        "app": f["app"], "account": f["account"], "result": f["result"], "when": when,
        "matched": {"former work address": "a former work address",
                    "address HR holds": "a private address HR holds"}.get(f["matched_by"]),
        "closed": moment(f["closed_utc"], office) if f["closed_utc"] else None, "last_used": used,
        "how_found": f["how_found"], "next_step": f["next_step"], "cause": f["cause"], "repair": f["repair"],
        "monthly": price["monthly"] if price else None, "yearly": bool(price and price["yearly"]),
        "candidates": f["candidates"],
    }


def view(result: dict) -> dict:
    """What the screen shows. Employee numbers and file hashes stay in the evidence file."""
    people = []
    for p in result["people"]:
        shown = [_finding(f, p) for f in p["findings"]]
        closings = [f["hours"] for f in p["findings"] if f["hours"] is not None]
        people.append({
            "name": p["name"], "office": p["office"], "last_day": day(date.fromisoformat(p["last_day"])),
            "group": p["group"], "cause": p["cause"], "accounts": len(shown),
            "problems": [f for f in shown if f["result"] != "same day"],
            "latest": (f"last account closed {_hours(max(closings))} "
                       f"{'after' if max(closings) > 0 else 'before'} midnight") if closings else "no account found",
        })
    card = None
    if c := result["card"]:
        person = next(p for p in result["people"] if p["name"] == c["name"])
        card = {**_finding(c, person), "name": c["name"], "office": c["office"], "group": c["group"],
                "last_day": day(date.fromisoformat(c["last_day"]))}
    return {
        "level": result["level"], "sentence": result["sentence"], "counts": result["counts"], "card": card,
        "people": people, "checked": result["checked"], "not_checked": result["not_checked"],
        "ask_finance": [{**c, "date": day(date.fromisoformat(c["date"]))} for c in result["ask_finance"]],
        "not_software": [c["description"] for c in result["not_software"]], "money": result["money"],
    }


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/check")
def run_check(level: int = Level) -> dict:
    return view(check.run(bundle(), level))


@app.get("/api/evidence.csv")
def download(level: int = Level) -> Response:
    text = evidence.to_csv(bundle(), check.run(bundle(), level))
    name = f"leaver-evidence-2026-q4-choice-{level}.csv"
    return Response(text, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/score")
def score() -> dict:
    return json.loads((STATIC / "score.json").read_text())
