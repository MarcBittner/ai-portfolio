from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import costs, papers, rule, search, sqlrun, ways

STATIC = Path(__file__).parent / "static"
WHO = {"contracts": "Contracts team: what does the contract say?", "finance": "Finance team: what did we pay?", "both": "Finance and contracts: did we get what was agreed?"}

app = FastAPI(title="Which question helper first", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# Fail at start, not on a visitor's press.
sqlrun.database()


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


def clauses():
    text = {p["id"]: p for p in papers.passages()}
    return [{"old": text[old], "new": text[new], "from": day} for old, (new, day) in papers.REPLACED.items()]


@app.get("/api/start")
def start():
    return {"menu": [ways.question(i) for i in ways.load("questions.json")["menu"]], "who": WHO, "rule": rule.SENTENCE, "prices": costs.PRICES,
            "database": {"hours": costs.DATABASE_HOURS, "vcores": round(costs.DATABASE_VCORES, 3), "gb": costs.DATABASE_GB}, "search_hours": costs.SEARCH_HOURS,
            "clauses": clauses(), "size": {"passages": len(search.everything()), "rows": len(sqlrun.bill.rows()), "questions": len(ways.questions())}}


@app.get("/api/run")
def run(q: str, who: str):
    if q not in {item["id"] for item in ways.questions()} or who not in WHO:
        raise HTTPException(422, "Choose a question and an asker from the menus.")
    try:
        out = ways.run(q, who)
    except ways.NoRecording as missing:
        raise HTTPException(409, "There is no recorded answer for what the search found.") from missing
    for a in out["answers"]:
        for p in a["passages"]:
            if p["id"] in papers.REPLACED:
                p["replaced_from"] = papers.REPLACED[p["id"]][1]
    return out
