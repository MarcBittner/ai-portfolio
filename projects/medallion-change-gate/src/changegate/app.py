from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import gate, models, source

app = FastAPI(title="Source change gate")
PAGE = Path(__file__).parent / "web" / "index.html"


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    today = gate.build(source.base(), gate.silver_sql())
    return {"changes": [{"id": k, "label": v["label"], "ticket": v["ticket"], "ddl": v["ddl"]}
                        for k, v in source.CHANGES.items()],
            "gold": today["gold"], "tests": today["tests"], "models": dict(gate.silver_sql(), **models.GOLD)}


@app.get("/api/run/{change}")
def run(change: str, fixed: bool = False):
    if change not in source.CHANGES:
        raise HTTPException(404, "change: not one of " + ", ".join(source.CHANGES))
    return gate.run(change, fixed)
