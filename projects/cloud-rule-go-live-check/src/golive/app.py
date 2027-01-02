import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from golive import engine, report

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Cloud rule go-live check", openapi_url=None, docs_url=None, redoc_url=None)


class Press(BaseModel):
    rule: Literal[1, 2, 3]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/api/start")
def start():
    services = engine.services()
    return {
        "rules": [{"id": k, "promise": v} for k, v in engine.RULES.items()],
        "services": len(services),
        "teams": len({s["team"] for s in services}),
        "clouds": {name: sum(s["cloud"] == key for s in services) for key, name in engine.CLOUDS.items()},
    }


def run(work):
    try:
        return work()
    except (RuntimeError, OSError) as error:
        raise HTTPException(424, f"The rule program did not answer: {error}") from error


@app.post("/api/test")
def test(press: Press):
    return run(lambda: report.test(press.rule))


@app.get("/api/row/{rule}/{service_id}")
def row(rule: int, service_id: str):
    if rule not in engine.RULES:
        raise HTTPException(404, "No such rule.")
    found = run(lambda: report.row(rule, service_id))
    if found is None:
        raise HTTPException(404, "No such service.")
    return found


app.mount("/static", StaticFiles(directory=STATIC), name="static")


def main():
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), access_log=False)
