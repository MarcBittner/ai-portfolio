"""The page and its two calls. Nothing a visitor does is stored, so visitors cannot see each other."""

import logging
import threading
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from loangate import check, db, tools

STATIC = Path(__file__).resolve().parent / "static"
PROPOSED = "one_property"
QUESTION = "What share of our property loans in Ashby County is late?"
# One run at a time keeps memory small; a run takes about as long as its queries.
RUNNING = threading.Lock()

# The server's own log setup prints these lines; each tool call writes one.
tools.log.setLevel(logging.INFO)
logging.getLogger("mcp").setLevel(logging.WARNING)

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class Proposal(BaseModel):
    change: tools.Change


def lines_of(change: str) -> dict:
    """The real lines of the file for one choice."""
    if change == "today":
        text = (db.ROOT / "semantic" / "today.yml").read_text().splitlines()
        start = text.index("  - name: property")
        return {"file": "semantic/today.yml", "lines": [f" {line}" for line in text[start:start + 13]]}
    lines = [line for line in check.diff(change)[2:] if not line.startswith("@@")]
    out = {"file": f"semantic/{change}.yml", "lines": lines}
    if change == "main_property":
        table = (db.ROOT / "dbt" / "models" / "main_property.sql").read_text().strip()
        out["table"] = {"file": "dbt/models/main_property.sql", "text": table}
    return out


@app.get("/health")
def health() -> dict:
    return {"ok": db.rows("select count(*) as n from loan_month")[0]["n"] > 0}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/start")
def start() -> dict:
    return {"question": QUESTION, "proposed": PROPOSED,
            "files": {change: lines_of(change) for change in ("today", "one_property", "main_property")}}


@app.post("/api/test")
def test(proposal: Proposal) -> dict:
    with RUNNING:
        run = check.test_change(proposal.change)
    # The page needs only the questions that did not go as they should.
    run["questions"] = [{k: r[k] for k in ("id", "group", "question", "outcome")}
                        for r in run["questions"] if r["outcome"] not in ("right", "unanswered")]
    run["wrong_picks"] = [{"question": r["question"]} for r in run["wrong_picks"]]
    return run
