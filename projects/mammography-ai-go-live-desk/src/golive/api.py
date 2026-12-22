import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, data, logs, readiness

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Mammography AI go-live desk")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

lock = threading.Lock()
sites = data.build()


class Fix(BaseModel):
    key: str


class Assign(BaseModel):
    engineer: str


class Log(BaseModel):
    text: str = Field(max_length=20000)


def find(site_id: str) -> dict:
    if site_id not in sites:
        raise HTTPException(404, "Unknown site")
    return sites[site_id]


def detail(site: dict) -> dict:
    return readiness.summary(site) | {
        "checks": readiness.checks(site), "order": site["order"], "log": site["log"],
        "cloud_plan": readiness.cloud_plan(site) if site["model"] == "on-premise" else None}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/portfolio")
def portfolio():
    with lock:
        rows = sorted((readiness.summary(s) for s in sites.values()),
                      key=lambda r: (r["stage"] == "Live", r["go_live"]))
        return {"sites": rows, "team": readiness.team(sites), "recurring": readiness.recurring(sites)}


@app.get("/api/sites/{site_id}")
def site_detail(site_id: str):
    with lock:
        return detail(find(site_id))


@app.post("/api/sites/{site_id}/fix")
def apply_fix(site_id: str, body: Fix):
    with lock:
        site = find(site_id)
        if body.key not in {c["key"] for c in readiness.checks(site) if not c["ok"]}:
            raise HTTPException(409, "That check is not failing")
        readiness.fix(site, body.key)
        return detail(site)


@app.post("/api/sites/{site_id}/assign")
def assign(site_id: str, body: Assign):
    with lock:
        site = find(site_id)
        if body.engineer not in {e["id"] for e in data.ENGINEERS}:
            raise HTTPException(404, "Unknown engineer")
        site["engineer"] = body.engineer
        return detail(site)


@app.post("/api/sites/{site_id}/update")
def draft_update(site_id: str, request: Request):
    with lock:
        site = find(site_id)
        items = [c["title"] for c in readiness.checks(site) if not c["ok"]]
        name, go_live = site["name"], site["go_live"]
    return ai.customer_update(name, go_live, items, request.client.host if request.client else "")


@app.post("/api/diagnose")
def diagnose(body: Log):
    return {"findings": [f | {"fix": readiness.PLAYBOOKS[f["key"]][1]} for f in logs.diagnose(body.text)]}


@app.post("/api/reset")
def reset():
    with lock:
        sites.clear()
        sites.update(data.build())
    return {"status": "reset"}
