"""HTTP: one page, one question, one yes or no. No sign-in; a cookie keeps visitors apart."""
import os
import re
import secrets
import tempfile
from functools import lru_cache
from pathlib import Path
from statistics import mean
from typing import Literal

from fastapi import Depends, FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .adapters import Records, RecordUnavailable
from .plant import PLANT_OFFSET
from .service import Service

STATIC = Path(__file__).parent / "static"
PRICE = {"claude-sonnet-5-6": (2.0, 10.0)}  # USD per million tokens, in and out
PRICE_PAGE = "https://platform.claude.com/docs/en/about-claude/pricing"
PRICE_READ = "1 January 2027"

app = FastAPI(title="Overnight scrap cause finder", docs_url=None, redoc_url=None, openapi_url=None)


@lru_cache(maxsize=1)
def service() -> Service:
    folder = Path(os.environ.get("DATA_DIR") or tempfile.mkdtemp(prefix="scrapcause-"))
    folder.mkdir(parents=True, exist_ok=True)
    return Service(folder)


def visitor(request: Request, response: Response) -> str:
    sid = request.cookies.get("visitor", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,40}", sid):
        sid = secrets.token_urlsafe(18)
        response.set_cookie("visitor", sid, httponly=True, samesite="strict", max_age=86400)
    return sid


class Find(BaseModel):
    missing: Literal["log", "order", "procedure"] | None = None


class Decide(BaseModel):
    token: str = Field(max_length=64)
    yes: bool
    reason: str = Field(default="", max_length=200)


def chart(missing: str | None) -> list[dict] | None:
    try:
        log = Records(service().db, "C01", missing).machine_log()
    except RecordUnavailable:
        return None
    hours: dict[str, list] = {}
    for row in log:
        if row["line"] == 4 and row["kind"] == "row":
            hours.setdefault(f"{row['at'] + PLANT_OFFSET:%H}", []).append(row)
    return [{"hour": hour, "scrap": round(mean(r["scrap"] for r in rows), 1),
             "wall": round(mean(r["wall"] for r in rows), 3)} for hour, rows in hours.items() if len(rows) > 1]


def allowed(missing: str | None) -> dict | None:
    """The wall the work order allows, before and after the tube change."""
    try:
        orders = Records(service().db, "C01", missing).orders()
    except RecordUnavailable:
        return None
    walls = {o["kind"]: o["wall"] for o in orders if "wall" in o}
    change = next(o["at"] for o in orders if o["kind"] == "changeover") + PLANT_OFFSET
    return {"before": walls["running"], "after": walls["changeover"], "tolerance": 0.025,
            "hour": f"{change:%H}", "minute": change.minute, "clock": f"{change:%H:%M}"}


def cost(model: dict) -> dict:
    price = PRICE.get(model["model"] or "")
    one = None
    if price and model["tokens_in"] is not None:
        one = (model["tokens_in"] * price[0] + model["tokens_out"] * price[1]) / 1e6
    elif model["source"] == "rules":
        one = 0.0
    return {"answer_usd": one, "month_usd": None if one is None else one * 200, "price": price,
            "page": PRICE_PAGE, "read": PRICE_READ}


@app.get("/health")
def health():
    service()
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/chart")
def chart_data(missing: Literal["log", "order", "procedure"] | None = None):
    return {"hours": chart(missing), "allowed": allowed(missing)}


@app.post("/api/find")
def find(body: Find, sid: str = Depends(visitor)):
    view = service().find(sid, body.missing)
    proposal = view["proposal"]
    if proposal:
        view["proposal"] = {k: proposal[k] for k in ("token", "text", "from", "to")}
    view["cost"] = cost(view["model"])
    return view


@app.post("/api/decide")
def decide(body: Decide, sid: str = Depends(visitor)):
    outcome = service().decide(sid, body.token, body.yes, body.reason)
    return {**outcome, "puller": service().machine(sid)["puller"]}


@app.get("/api/runlog")
def runlog(sid: str = Depends(visitor)):
    log = service().runlog(sid)
    if not log:
        return JSONResponse({"detail": "Find the cause first; there is no run yet."}, status_code=409)
    return JSONResponse(log, headers={"Content-Disposition": 'attachment; filename="run-log.json"',
                                      "Set-Cookie": f"visitor={sid}; Path=/; HttpOnly; SameSite=Strict"})


@app.get("/api/count")
def count():
    return service().count()


@app.post("/api/reset")
def reset(sid: str = Depends(visitor)):
    service().reset(sid)
    return {"puller": service().machine(sid)["puller"]}
