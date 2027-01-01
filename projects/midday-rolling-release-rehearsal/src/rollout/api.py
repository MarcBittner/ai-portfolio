"""The web page's API. One rehearsal runs at a time; each visitor keeps a fleet of their own."""

import copy
import logging
import secrets
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import lab
from .verdict import verdict

WEB = Path(__file__).parent / "web"
KEEP = 200

app = FastAPI(title="Midday rolling release rehearsal", docs_url=None, redoc_url=None, openapi_url=None)
visitors: OrderedDict = OrderedDict()
runs: OrderedDict = OrderedDict()
busy = threading.Lock()
log = logging.getLogger(__name__)

Visitor = Header(alias="X-Visitor", pattern=r"^[A-Za-z0-9-]{8,64}$")


class Plan(BaseModel):
    fault: Literal["none", "crash", "orders", "leak", "config"]
    batch: Literal[1, 2, 4]
    drain: Literal[0, 1, 5]
    watch: Literal[3, 6, 15]
    limit: Literal[1, 5, 40]


def visitor(key):
    entry = visitors.setdefault(key, {"fleet": lab.new_fleet(), "plan": None, "last": None})
    visitors.move_to_end(key)
    while len(visitors) > KEEP:
        visitors.popitem(last=False)
    return entry


def start(key, work):
    """Run `work(job)` in the background, unless another rehearsal is running."""
    if not busy.acquire(blocking=False):
        raise HTTPException(409, "Another rehearsal is running. Try again in about a minute.")
    job = {"owner": key, "done": False, "run": None, "prefix": "", "body": {}}
    run_id = secrets.token_urlsafe(9)
    runs[run_id] = job
    while len(runs) > KEEP:
        runs.popitem(last=False)

    def background():
        try:
            work(job)
        except Exception:
            log.exception("rehearsal failed")
            job["body"]["error"] = "The rehearsal could not be run. Press Reset sample data and try again."
        finally:
            job["done"] = True
            busy.release()

    threading.Thread(target=background, daemon=True).start()
    return {"run": run_id}


def rehearse(job, settings, fleet, prefix=""):
    job["run"] = run = lab.Run(settings, fleet)
    job["prefix"] = prefix
    result = run.execute()
    result["verdict"] = verdict(result)
    if result["failure"] and result["failure"]["kind"] in ("task", "time"):
        log.warning("ansible output:\n%s", run.log_tail)
    return result


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/static/{name}")
def static(name: Literal["app.js", "style.css"]):
    return FileResponse(WEB / name)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state(key: str = Visitor):
    entry = visitors.get(key) or {"fleet": lab.new_fleet(), "plan": None, "last": None}
    return {"boxes": lab.boxes(entry["fleet"]), "plan": entry["plan"], "last": entry["last"],
            "faults": lab.FAULTS, "minimum": lab.MINIMUM, "least": lab.LEAST}


@app.post("/api/rollout")
def rollout(plan: Plan, key: str = Visitor):
    entry = visitor(key)
    plan = plan.model_dump()

    def work(job):
        # The same plan again meets the fleet it left behind; a changed plan starts from the old release.
        fleet = copy.deepcopy(entry["fleet"]) if plan == entry["plan"] else lab.new_fleet()
        result = rehearse(job, {**plan, "minimum": lab.MINIMUM}, fleet)
        entry.update(fleet=fleet, plan=plan, last=result)
        job["body"].update(result=result, boxes=lab.boxes(fleet))

    return start(key, work)


@app.post("/api/compare")
def compare(plan: Plan, key: str = Visitor):
    entry = visitor(key)
    plan = plan.model_dump()

    def work(job):
        last = entry["last"]
        # A run that started from the old release with this plan is the same comparison: use it.
        reuse = last and entry["plan"] == plan and last["changed"] and not last["repaired"]
        chosen = last if reuse else rehearse(job, {**plan, "minimum": lab.MINIMUM}, lab.new_fleet(), "Your plan: ")
        whole = {**plan, "batch": len(lab.HOSTS), "minimum": 0}
        everything = rehearse(job, whole, lab.new_fleet(), "All at once: ")
        job["body"]["compare"] = {"plan": chosen, "all_at_once": everything, "reused": bool(reuse)}

    return start(key, work)


@app.get("/api/run/{run_id}")
def progress(run_id: str, key: str = Visitor):
    job = runs.get(run_id)
    if not job or job["owner"] != key:
        raise HTTPException(404, "No such run")
    body = {"done": job["done"], **job["body"]}
    if not job["done"] and job["run"]:
        live = job["run"].progress()
        body.update(live, stage=job["prefix"] + live["stage"])
    return body


@app.post("/api/reset")
def reset(key: str = Visitor):
    if busy.locked() and any(j["owner"] == key and not j["done"] for j in runs.values()):
        raise HTTPException(409, "Your rehearsal is still running.")
    visitors.pop(key, None)
    return {"status": "reset"}
