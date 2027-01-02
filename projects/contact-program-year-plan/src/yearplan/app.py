"""The page and its two calls. Nothing is kept: every press reads the five files again."""

import os
import threading
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import count, finder, planner, records

WEB = Path(__file__).resolve().parent / "web"


def data_dir():
    return Path(os.environ.get("DATA_DIR") or Path(__file__).resolve().parents[2] / "data")


@asynccontextmanager
async def warm(_):
    # The count takes seconds on a small machine, so it starts before anyone presses the button.
    threading.Thread(target=practice_count, daemon=True).start()
    yield


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=warm)
COUNTING = threading.Lock()


class Ask(BaseModel):
    choice: Literal["fundraising", "admissions", "both"]


@lru_cache(maxsize=1)
def counted():
    # The practice files are part of the image and do not change while it runs.
    return count.run(data_dir())


def practice_count():
    with COUNTING:
        return counted()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    rec = records.load(data_dir() / "college")
    programs = []
    for row in rec["programs"].to_dict("records"):
        if row["contacts_for"]:
            programs.append({"kind": row["contacts_for"], "name": row["program"], "price": int(row["yearly_price"]),
                             "people": int(row["people_paid_for"]), "say_no": words(row["last_day_to_say_no"]),
                             "ends": words(row["contract_end"])})
    return {"programs": sorted(programs, key=lambda p: p["kind"], reverse=True)}


def words(stamp):
    return planner.long_date(planner.date.fromisoformat(stamp))


def piece(item):
    months = finder.month_names(item["months"])
    return {k: item[k] for k in ("work", "department", "program", "evidence", "records", "sure", "confirm")} | {
        "when": months if len(item["months"]) == 12 else f"in {months}"}


def money(amount):
    return f"${amount:,}"


def sentence(plan):
    if plan["choice"] == "both":
        return (f"Keep both: next year costs the whole budget of {money(plan['total_plan'])}, "
                "and no piece of work has to move.")
    gap = plan["total_budget"] - plan["total_plan"]
    cost = f"{money(abs(gap))} {'less' if gap >= 0 else 'more'} than the budget"
    moving = len(plan["losing"])
    pieces = "1 piece of work must move first" if moving == 1 else f"{moving} pieces of work must move first"
    return f"Keep the {plan['choice']} program: next year costs {cost}, and {pieces}."


@app.post("/api/plan")
def make(ask: Ask):
    rec = records.load(data_dir() / "college")
    found = finder.find(rec)
    plan = planner.make(rec, ask.choice, found)
    every = {c: planner.make(rec, c, found)["total_plan"] for c in planner.CHOICES}
    both_line = ("Keeping both costs " + " and ".join(
        f"{money(abs(every['both'] - every[c]))} {'more' if every['both'] >= every[c] else 'less'} than keeping "
        f"the {c} program alone" for c in ("admissions", "fundraising")) + ", and no work has to move.")
    support = plan["support"]
    move = [s for s in plan["steps"] if s["kind"] in ("copy", "setup", "try")]
    if move:
        provider_line = (f"The {support['name'].lower()} also runs the nightly file between the two programs, so do "
                         f"not replace it while the contacts move, {planner.long_date(move[0]['start'])} to "
                         f"{planner.long_date(move[-1]['by'])}.")
    else:
        provider_line = (f"The {support['name'].lower()} also runs the nightly file between the two programs, so a "
                         "change of provider has to carry that file along.")
    return {
        "sentence": sentence(plan),
        "closing": "Every piece of work we found has a place. Now the named people decide.",
        "money": plan["money"], "total_budget": plan["total_budget"], "total_plan": plan["total_plan"],
        "year_after": None if plan["choice"] == "both" else plan["year_after"],
        "extra_year": (f"There is not time to end the {plan['old']} contract before its last day to say no, so it "
                       "runs one more year. The money above shows it." if plan["extra_year"] else ""),
        "both_line": both_line,
        "losing": [piece(w) for w in plan["losing"]],
        "questions": [piece(q) | {"ask": q["ask"], "question": q["question"]} for q in plan["questions"]],
        "ended": [f"{e['work']} ({e['department']}): the list says it ended in {finder.month_names([int(e['ended'][5:])])}"
                  f" {e['ended'][:4]}, and no record shows use since. It moves nowhere." for e in plan["ended"]],
        "steps": [{"what": s["what"], "by": planner.long_date(s["by"]), "who": s["who"], "decides": s["decides"]}
                  for s in plan["steps"]],
        "provider_line": provider_line,
        "found_total": len(found["work"]),
        "programs_total": len({w["program"] for w in found["work"]}),
        "count": practice_count(),
    }


@app.get("/")
def home():
    return FileResponse(WEB / "index.html")


app.mount("/", StaticFiles(directory=WEB), name="web")
