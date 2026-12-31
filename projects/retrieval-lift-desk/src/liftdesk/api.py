from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse

from . import retrieval, study

app = FastAPI(title="Retrieval lift desk")
PAGE = Path(__file__).parent / "static" / "index.html"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def page():
    return PAGE.read_text(encoding="utf-8")


@app.get("/api/search")
def search(q: str = Query(min_length=1, max_length=200), system: str = Query("hybrid", pattern="^(keyword|vector|hybrid)$")):
    return retrieval.search(q, system)


@app.get("/api/retrieval")
def scores():
    return retrieval.evaluate()


@app.get("/api/adoption")
def adoption(effect: float = Query(1.5, ge=-3, le=3), selection: float = Query(3.0, ge=0, le=6), drift: float = Query(0.0, ge=0, le=1)):
    return study.adoption(round(effect, 1), round(selection, 1), round(drift, 2))


@app.get("/api/ab")
def ab(lift: float = Query(0.03, ge=-0.1, le=0.1), lost: float = Query(0.0, ge=0, le=0.3)):
    return study.ab_test(round(lift, 3), round(lost, 2))
