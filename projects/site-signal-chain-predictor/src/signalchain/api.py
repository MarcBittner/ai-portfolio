import os
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import data, reader, rules

app = FastAPI(title="Site signal chain predictor")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
# The screen, the brief and the check must use one reading of a note, or their scores could differ.
notes_read: dict[str, dict] = {}


class Week(BaseModel):
    """The browser says which week it looks at, so visitors do not move each other."""

    week: int = Field(ge=0, lt=len(data.WEEKS))


class Edited(Week):
    text: str = Field(min_length=1, max_length=4000)


@app.exception_handler(StarletteHTTPException)
async def lost(request: Request, error: StarletteHTTPException):
    if error.status_code == 404 and request.method == "GET" and not request.url.path.startswith(("/api/", "/assets/")):
        return RedirectResponse("/")
    return await http_exception_handler(request, error)


def visitor_of(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0]


def raw(site_id: str, week: int) -> list[dict]:
    return [{**rec, "new": week > 0 and i == week, "agent_companies": data.AGENT_COMPANIES.get(rec["agent"])}
            for i, batch in enumerate(data.SITES[site_id]["batches"][: week + 1]) for rec in batch]


def read(note: str, visitor: str, retry: bool) -> dict:
    known = notes_read.get(note)
    if known is None or (retry and known["source"] == reader.RULES):
        known = notes_read[note] = reader.read_note(note, visitor)
    return known


def analyse(site_id: str, week: int, visitor: str, retry: bool = False) -> dict:
    records = raw(site_id, week)
    for rec in records:
        rec["note_reading"] = None
        if rec["kind"] is None:
            rec["note_reading"] = read(rec["detail"], visitor, retry)
            rec["kind"] = rec["note_reading"]["kind"]
    result = rules.analyse(records, data.SITES[site_id]["parcels"], date.fromisoformat(data.WEEKS[week]))
    return {"records": result.pop("events"), **result}


def heading(site_id: str) -> dict:
    return {"id": site_id, "name": data.SITES[site_id]["name"], "kind": data.SITES[site_id]["kind"]}


def calendar(week: int) -> dict:
    return {"week": week, "as_of": data.WEEKS[week], "last_week": len(data.WEEKS) - 1}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/records")
def records() -> dict:
    return {**calendar(0), "sites": [{**heading(s), "records": raw(s, 0)} for s in data.SITES]}


@app.post("/api/connect")
def connect(at: Week, request: Request) -> dict:
    visitor = visitor_of(request)
    sites = []
    for site_id in data.SITES:
        previous = analyse(site_id, at.week - 1, visitor)["score"] if at.week else None
        sites.append({**heading(site_id), **analyse(site_id, at.week, visitor, retry=True), "previous_score": previous})
    return {**calendar(at.week), "kinds": {k: v[0] for k, v in rules.KINDS.items()},
            "bands": {"Pursue": rules.PURSUE, "Watch": rules.WATCH}, "sites": sites}


def listed(items: list[str]) -> str:
    return " and ".join([", ".join(items[:-1]), items[-1]])


def citable(result: dict) -> list[dict]:
    return [e for e in result["records"] if e["status"] == "counted" and e["kind"] not in rules.SENSITIVE]


def template(site: dict, result: dict, internal: bool) -> str:
    step = ("Worth a first call to the buyer's agent this week." if result["band"] == "Pursue"
            else "Worth watching. Do not spend bid time yet.")
    facts = [f"- {e['date']}, lot {e['lot']}: {rules.KINDS[e['kind']][0].lower()} [{e['id']}]" for e in citable(result)]
    for link in result["links"]:
        refs = " ".join(f"[{i}]" for i in link["records"])
        facts.append(f"- Lots {listed(link['lots'])} were bought by companies that share one registered agent {refs}")
    return (f"{site['address']} and its neighbours: a possible new project, scored {result['score']} out of 100.\n\n"
            "What the public record shows:\n" + "\n".join(facts)
            + (f"\n\n{reader.INTERNAL}" if internal else "") + f"\n\n{step}")


def for_client(site_id: str, week: int, request: Request) -> tuple[dict, dict]:
    if site_id not in data.SITES:
        raise HTTPException(404, "No such site")
    result = analyse(site_id, week, visitor_of(request))
    public = {e["id"] for e in citable(result)}
    internal = any(e["status"] == "counted" and e["id"] not in public for e in result["records"])
    return result, {"score": result["score"], "citable": public, "parcels": data.SITES[site_id]["parcels"],
                    "internal": internal}


@app.post("/api/sites/{site_id}/brief")
def brief(site_id: str, at: Week, request: Request) -> dict:
    result, limits = for_client(site_id, at.week, request)
    if result["band"] == "Leave":
        raise HTTPException(409, "No client brief is written for a site scored Leave.")
    # The model is given only what may be said to a client.
    text = template(data.SITES[site_id], result, limits["internal"])
    return reader.write_brief(text, text, **limits, visitor=visitor_of(request))


@app.post("/api/sites/{site_id}/check")
def check(site_id: str, edited: Edited, request: Request) -> dict:
    _, limits = for_client(site_id, edited.week, request)
    return {"problems": reader.brief_problems(edited.text, **limits)}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
