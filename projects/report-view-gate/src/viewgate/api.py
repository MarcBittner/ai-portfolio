from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from viewgate import data, engine

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Report view gate")


class Change(BaseModel):
    sql: str = Field(min_length=1, max_length=4_000)
    feed_late: bool = False


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/vue.js")
def vue():
    return FileResponse(STATIC / "vue.js", media_type="text/javascript")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/meta")
def meta():
    live = engine.check(data.LIVE_SQL)
    return {"live_sql": data.LIVE_SQL, "live": live["clients"], "proposals": data.PROPOSALS, "days": data.DAYS}


@app.post("/api/check")
def check(change: Change):
    try:
        return engine.check(change.sql, change.feed_late)
    except engine.Refused as error:
        raise HTTPException(422, str(error)) from None
