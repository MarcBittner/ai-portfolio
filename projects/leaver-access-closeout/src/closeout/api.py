import csv
import io
import threading
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .apps import TimedOut
from .engine import Case, Refused

app = FastAPI(title="Leaver access close-out")
PAGE = Path(__file__).parent / "static" / "index.html"
state = {"case": Case()}
lock = threading.Lock()  # visitors share one ticket


class Owner(BaseModel):
    new_owner: str = Field(max_length=20)


class Tag(BaseModel):
    asset_tag: str = Field(max_length=20)


def act(action: Callable[[Case], str]) -> dict:
    with lock:
        try:
            return {"message": action(state["case"]), **state["case"].view()}
        except Refused as e:
            raise HTTPException(e.code, str(e)) from None
        except TimedOut:
            raise HTTPException(424, "The other system did not answer in time. Nothing is counted as removed. "
                                     "Retry: it reads the account first.") from None


def known(key: str) -> str:
    if key not in state["case"].accounts:
        raise HTTPException(404, "No such account")
    return key


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/case")
def case() -> dict:
    with lock:
        return state["case"].view()


@app.post("/api/run")
def run() -> dict:
    return act(lambda c: c.run())


@app.post("/api/accounts/{key}/remove")
def remove(key: str) -> dict:
    known(key)
    return act(lambda c: c.remove(key))


@app.post("/api/accounts/{key}/transfer")
def transfer(key: str, body: Owner) -> dict:
    known(key)
    return act(lambda c: c.transfer(key, body.new_owner))


@app.post("/api/secrets/rotate")
def rotate() -> dict:
    return act(lambda c: c.rotate_secrets())


@app.post("/api/device/receive")
def receive(body: Tag) -> dict:
    return act(lambda c: c.receive_laptop(body.asset_tag))


@app.post("/api/close")
def close() -> dict:
    return act(lambda c: c.close())


@app.get("/api/evidence.csv")
def evidence() -> Response:
    out = io.StringIO()
    writer = csv.DictWriter(out, ["ticket", "person", "time_utc", "item", "action", "result", "proof", "by"])
    writer.writeheader()
    with lock:
        c = state["case"]
        for e in c.evidence:
            row = {k: v for k, v in e.items() if k != "time"}
            writer.writerow({"ticket": c.ticket, "person": c.person["id"], "time_utc": e["time"], **row})
        name = f"{c.ticket}-evidence.csv"
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"content-disposition": f'attachment; filename="{name}"'})


@app.post("/api/reset")
def reset() -> dict:
    with lock:
        state["case"] = Case()
        return {"message": "Sample data reset.", **state["case"].view()}
