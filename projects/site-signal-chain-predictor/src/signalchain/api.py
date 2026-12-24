import os
import threading
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data, reader, rules

app = FastAPI(title="Site signal chain predictor")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
# How many later batches each site has received. Visitors share it; a restart clears it.
weeks: dict[str, int] = {}
notes_read: dict[str, dict] = {}
lock = threading.Lock()


class Edited(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


def site_of(site_id: str) -> dict:
    if site_id not in data.SITES:
        raise HTTPException(404, "No such site")
    return data.SITES[site_id]


def visitor_of(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0]


def raw(site_id: str, week: int) -> tuple[str, list[dict]]:
    batches = data.SITES[site_id]["batches"][: week + 1]
    return batches[-1][0], [{**rec, "new": week > 0 and i == week} for i, (_, batch) in enumerate(batches)
                            for rec in batch]


def read(note: str, visitor: str) -> dict:
    if note in notes_read:
        return notes_read[note]
    got = reader.read_note(note, visitor)
    if got["source"] != reader.RULES:
        notes_read[note] = got
    return got


def analyse(site_id: str, week: int, visitor: str) -> dict:
    as_of, records = raw(site_id, week)
    for rec in records:
        rec["note_reading"] = None
        if rec["kind"] is None:
            rec["note_reading"] = read(rec["detail"], visitor)
            rec["kind"] = rec["note_reading"]["kind"]
    result = rules.analyse(records, data.SITES[site_id]["parcels"], date.fromisoformat(as_of))
    return {"as_of": as_of, "records": result.pop("events"), **result}


def summary(site_id: str, week: int) -> dict:
    site = data.SITES[site_id]
    as_of, records = raw(site_id, week)
    return {"id": site_id, "name": site["name"], "kind": site["kind"], "as_of": as_of, "count": len(records),
            "week": week, "more": week + 1 < len(site["batches"])}


def connected(site_id: str, week: int, visitor: str) -> dict:
    result = analyse(site_id, week, visitor)
    result["previous_score"] = analyse(site_id, week - 1, visitor)["score"] if week else None
    return {**summary(site_id, week), **result, "kinds": {k: v[0] for k, v in rules.KINDS.items()}}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sites")
def sites() -> list[dict]:
    return [summary(s, weeks.get(s, 0)) for s in data.SITES]


@app.get("/api/sites/{site_id}")
def site(site_id: str) -> dict:
    site_of(site_id)
    week = weeks.get(site_id, 0)
    return {**summary(site_id, week), "records": raw(site_id, week)[1]}


@app.post("/api/sites/{site_id}/connect")
def connect(site_id: str, request: Request) -> dict:
    site_of(site_id)
    return connected(site_id, weeks.get(site_id, 0), visitor_of(request))


@app.post("/api/sites/{site_id}/next-week")
def next_week(site_id: str, request: Request) -> dict:
    batches = site_of(site_id)["batches"]
    with lock:
        week = weeks.get(site_id, 0)
        if week + 1 >= len(batches):
            raise HTTPException(409, "No newer records for this site. Reset sample data to start again.")
        weeks[site_id] = week + 1
    return connected(site_id, week + 1, visitor_of(request))


def citable(result: dict) -> list[dict]:
    return [e for e in result["records"] if e["status"] == "counted" and e["kind"] not in rules.SENSITIVE]


def template(site: dict, result: dict) -> str:
    step = ("Worth a first call to the buyer's agent this week." if result["band"] == "Pursue"
            else "Worth watching. Do not spend bid time yet.")
    facts = [f"- {e['date']}, lot {e['lot']}: {rules.KINDS[e['kind']][0].lower()} [{e['id']}]" for e in citable(result)]
    for link in result["links"]:
        refs = " ".join(f"[{i}]" for i in link["records"])
        facts.append(f"- Lots {' and '.join(link['lots'])} were bought by companies that share one agent {refs}")
    return (f"{site['address']} and its neighbours: a possible new project, scored {result['score']} out of 100.\n\n"
            f"What the public record shows:\n" + "\n".join(facts) + f"\n\n{step}")


@app.post("/api/sites/{site_id}/brief")
def brief(site_id: str, request: Request) -> dict:
    site = site_of(site_id)
    visitor = visitor_of(request)
    result = analyse(site_id, weeks.get(site_id, 0), visitor)
    if result["band"] == "Leave":
        raise HTTPException(409, "Too little evidence to send a client. No brief is written for a Leave score.")
    text = template(site, result)
    # The model is given only what may be said to a client.
    ids = {e["id"] for e in citable(result)}
    return reader.write_brief(text, text, score=result["score"], citable=ids, parcels=site["parcels"],
                              visitor=visitor) | {"problems": []}


@app.post("/api/sites/{site_id}/check")
def check(site_id: str, edited: Edited, request: Request) -> dict:
    site = site_of(site_id)
    result = analyse(site_id, weeks.get(site_id, 0), visitor_of(request))
    ids = {e["id"] for e in citable(result)}
    return {"problems": reader.brief_problems(edited.text, result["score"], ids, site["parcels"])}


@app.post("/api/reset")
def reset() -> dict:
    with lock:
        weeks.clear()
        notes_read.clear()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
