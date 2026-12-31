from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .data import REQUESTS, TEAMS
from .service import check

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Agent permission rule finder")


class CheckIn(BaseModel):
    request_id: str = Field(max_length=20)
    loosened: bool = False


def _known(request_id):
    if request_id not in REQUESTS:
        raise HTTPException(422, "Pick one of the six requests.")
    return request_id


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/requests")
def requests():
    return [{"id": i, "label": f"{TEAMS[team]['name']}: {short}"} for i, (team, _, short, _) in REQUESTS.items()]


@app.post("/api/check")
def run_check(body: CheckIn):
    return check(_known(body.request_id), body.loosened)


@app.get("/api/settings/{request_id}")
def settings(request_id: str, loosened: bool = False):
    text = check(_known(request_id), loosened)["file"]
    return PlainTextResponse(text, media_type="application/json",
                             headers={"Content-Disposition": 'attachment; filename="managed-settings.json"'})


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
