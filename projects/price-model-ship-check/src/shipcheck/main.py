"""The page and its three questions. Nothing a visitor does is stored, so visitors cannot affect each other."""

from functools import cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from shipcheck import car, check

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="price-model-ship-check", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def known(choice, kind=None):
    if choice not in check.VERSIONS:
        raise HTTPException(422, "Choose 1, 2 or 3.")
    if kind is not None and kind not in check.KINDS:
        raise HTTPException(422, "That is not one of the eight kinds of car.")


@cache
def practice():
    con = check.connect()
    try:
        return check.practice_summary(con)
    finally:
        con.close()


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/facts")
def facts():
    con = check.connect()
    try:
        row = con.execute("SELECT count(*) AS cars, min(sold_on) AS first, max(sold_on) AS last FROM test_cars")
        return dict(row.fetchone())
    finally:
        con.close()


@app.get("/api/check")
def run_check(choice: str = "1"):
    known(choice)
    con = check.connect()
    try:
        result = check.check_test_cars(con, choice)
        tuned = car.meta(con, "tuned")
    finally:
        con.close()
    trial = {"old": tuned["present"]["tune_miss"], "new": tuned[check.VERSIONS[choice]]["tune_miss"]}
    return {**result, "trial": trial, "sql": check.query("test_cars"), "practice": practice()}


@app.get("/api/car")
def sold_car(kind: str, choice: str = "1"):
    known(choice, kind)
    con = check.connect()
    try:
        return car.one_car(con, choice, kind)
    finally:
        con.close()
