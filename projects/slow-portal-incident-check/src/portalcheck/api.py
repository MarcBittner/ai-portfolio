"""One check, its records, one release question. The server keeps nothing a visitor does."""
import threading
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from . import records, rules, scores, wording
from .report import facts_for, figures, hours_words, promise, report
from .services import SERVICES

HERE = Path(__file__).parent
STATIC = HERE / "static"
PAGE_SIZE = 200
progress: dict = {"cases": []}
_building = threading.Lock()


@lru_cache(maxsize=len(records.HALFHOURS))
def _analysed(key: str) -> tuple:
    data = records.build(records.HALFHOURS[key])
    result = rules.analyse(data)
    return result, figures(data, result)


def analysed(key: str) -> tuple:
    if key not in records.HALFHOURS:
        raise HTTPException(422, "There is no such half hour.")
    with _building:
        return _analysed(key)


@asynccontextmanager
async def lifespan(_: FastAPI):
    progress["cases"] = []
    threading.Thread(target=scores.run, args=(progress,), daemon=True).start()
    yield


app = FastAPI(title="Slow portal incident check", lifespan=lifespan, docs_url=None, redoc_url=None,
              openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/rules.yml")
def prometheus_rules() -> FileResponse:
    return FileResponse(STATIC / "slo-burn.rules.yml", media_type="text/plain")


@app.get("/api/start")
def start() -> dict:
    return {
        "halfhours": [{"key": k, "label": c["label"]} for k, c in records.HALFHOURS.items()],
        "services": [{"name": n, "title": s["title"]} for n, s in SERVICES.items()],
    }


class Check(BaseModel):
    model_config = ConfigDict(extra="forbid")
    halfhour: str


@app.post("/api/check")
def check(body: Check) -> dict:
    result, figs = analysed(body.halfhour)
    case = records.HALFHOURS[body.halfhour]
    rows = []
    for s in result["services"]:
        rows.append({
            "title": SERVICES[s["name"]]["title"], "promise": promise(s["name"]), "paging": s["paging"],
            "ticket": s["ticket"], "hours_left": hours_words(s), "bad_now": s["bad_now"],
            "requests_now": s["requests_now"], "worst_minute_bad": s["worst_minute_bad"],
            "pairs": [{k: p[k] for k in ("long", "short", "threshold", "severity", "long_burn", "short_burn",
                                          "long_bad", "fires")} for p in s["pairs"]],
        })
    return {
        "incident": result["incident"], "ticket": result["ticket"], "lines": result["lines"],
        "min_failed": rules.MIN_FAILED,
        "origin": SERVICES[result["origin"]]["title"] if result["origin"] else None,
        "owner": SERVICES[result["origin"]]["owner"] if result["origin"] else None,
        "path": [SERVICES[n]["title"] for n in result["path"]],
        "report": report(case, result),
        "wording": wording.recorded(body.halfhour, facts_for(case, result)),
        "services": rows,
        "figures": sorted(figs),
    }


@app.get("/api/records")
def lines(halfhour: str, fig: str, start: int = 0) -> dict:
    _, figs = analysed(halfhour)
    if fig not in figs or start < 0:
        raise HTTPException(422, "There is no such figure.")
    title, rows = figs[fig]
    return {"title": title, "total": len(rows), "start": start, "lines": rows[start:start + PAGE_SIZE]}


class Release(BaseModel):
    model_config = ConfigDict(extra="forbid")
    halfhour: str
    service: str
    rehearsed: bool = False
    on_duty: bool = False


@app.post("/api/release")
def release(body: Release) -> dict:
    result, _ = analysed(body.halfhour)
    if body.service not in SERVICES:
        raise HTTPException(422, "There is no such service.")
    return rules.release(result, body.service, body.rehearsed, body.on_duty)


@app.get("/api/score")
def score() -> dict:
    cases = list(progress["cases"])
    return {**scores.count(cases), "cases": cases}
