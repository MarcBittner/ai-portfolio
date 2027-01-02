"""Read-only: every press loads the exports again and runs the test. Nothing is stored."""

import json
import threading
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from replytest import damage, engine, paper, practice, records, sheet

STATIC = Path(__file__).parent / "static"
Reply = Query("A", pattern="^[ABC]$")



@asynccontextmanager
async def _lifespan(_):
    # The practice and damaged figures take a few seconds; have them ready before the first visitor asks.
    threading.Thread(target=_reference, daemon=True).start()
    yield


app = FastAPI(title="leaver finding reply test", docs_url=None, redoc_url=None, openapi_url=None, lifespan=_lifespan)


def _test(reply):
    files = engine.sample()
    result = engine.run(files, reply)
    holidays = {row["date"] for row in records.load(files)[0]["holidays.csv"]}
    return files, result, sheet.build(result, holidays)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/test")
def test(reply: str = Reply) -> dict:
    _, result, page = _test(reply)
    return {"decision": result["decision"], "page": page, "external": external(result)}


def external(result):
    return [
        {"question": "Can it lead to a wrong figure?",
         "answer": "A payout sent by somebody with no right to send it is money gone with nothing owed behind it. "
                   "Whether the books would catch it was not tested."},
        {"question": "How large?",
         "answer": f"Up to {engine.money(result['could_send_usd'])} in one day from these accounts. At least one of "
                   f"them was open past its deadline on {result['exposed_days']} days."},
    ]


@app.get("/api/paper")
def working_paper(reply: str = Reply) -> Response:
    files, result, page = _test(reply)
    return Response(paper.build(files, result, page), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="working-paper-reply-{reply}.zip"'})


@lru_cache(maxsize=1)
def _reference():
    files = engine.sample()
    tables, _ = records.load(files)
    control = engine.test_approval(tables, [])
    cases = practice.run()
    first = json.loads((engine.DATA / "first_run.json").read_text())
    logs = []
    for row in tables["exports.csv"]:
        if row["file"].startswith("signin_"):
            logs.append({"log": records.LABEL[row["file"]], "from": engine.nice(row["covers_from"]),
                         "days": (records.TODAY - row["covers_from"]).days, "rows": len(tables[row["file"]])})
    return {"table": engine.TABLE, "months": control["months"], "logs": logs, "lists": engine.join_counts(tables),
            "practice": cases, "first_run": first, "damaged": damage.noticed(files)}


@app.get("/api/reference")
def reference() -> dict:
    return _reference()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
