import csv
import io
import secrets
import threading
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .apps import TimedOut
from .engine import Case, Refused

app = FastAPI(title="Leaver access close-out")
PAGE = Path(__file__).parent / "static" / "index.html"
COOKIE = "ticket"
MAX_TICKETS = 500  # the ticket unused for longest makes room
tickets: OrderedDict[str, Case] = OrderedDict()
lock = threading.Lock()


class Owner(BaseModel):
    new_owner: str = Field(max_length=20)


class Tag(BaseModel):
    asset_tag: str = Field(max_length=20)


def start(response: Response) -> Case:
    key, case = secrets.token_urlsafe(16), Case()
    tickets[key] = case
    while len(tickets) > MAX_TICKETS:
        tickets.popitem(last=False)
    response.set_cookie(COOKIE, key, httponly=True, samesite="lax")
    return case


def find(request: Request) -> Case | None:
    key = request.cookies.get(COOKIE, "")
    if key not in tickets:
        return None
    tickets.move_to_end(key)
    return tickets[key]


def act(request: Request, action: Callable[[Case], str]) -> dict:
    with lock:
        case = find(request)
        if case is None:
            raise HTTPException(409, "Your sample ticket was started again because the demo restarted or was busy. "
                                     "Begin with Run offboarding." if COOKIE in request.cookies else
                                "This demo keeps your ticket apart with one cookie. Allow it and reload the page.")
        try:
            return {"message": action(case), **case.view()}
        except Refused as e:
            raise HTTPException(e.code, str(e)) from None
        except TimedOut:
            raise HTTPException(424, "The other system did not answer in time. Nothing is counted as removed. "
                                     "Retry: it reads the account first.") from None


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/case")
def case(request: Request, response: Response) -> dict:
    with lock:
        return (find(request) or start(response)).view()


@app.post("/api/run")
def run(request: Request) -> dict:
    return act(request, lambda c: c.run())


@app.post("/api/accounts/{key}/remove")
def remove(key: str, request: Request) -> dict:
    return act(request, lambda c: c.remove(key))


@app.post("/api/accounts/{key}/transfer")
def transfer(key: str, body: Owner, request: Request) -> dict:
    return act(request, lambda c: c.transfer(key, body.new_owner))


@app.post("/api/secrets/rotate")
def rotate(request: Request) -> dict:
    return act(request, lambda c: c.rotate_secrets())


@app.post("/api/device/receive")
def receive(body: Tag, request: Request) -> dict:
    return act(request, lambda c: c.receive_laptop(body.asset_tag))


@app.post("/api/close")
def close(request: Request) -> dict:
    return act(request, lambda c: c.close())


@app.get("/api/evidence.csv")
def evidence(request: Request) -> Response:
    out = io.StringIO()
    writer = csv.DictWriter(out, ["ticket", "person", "time_utc", "item", "action", "result", "proof", "by"])
    writer.writeheader()
    with lock:
        c = find(request) or Case()
        for e in c.evidence:
            row = {k: v for k, v in e.items() if k != "time"}
            writer.writerow({"ticket": c.ticket, "person": c.person["id"], "time_utc": e["time"], **row})
        name = f"{c.ticket}-evidence.csv"
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"content-disposition": f'attachment; filename="{name}"'})


@app.post("/api/reset")
def reset(request: Request, response: Response) -> dict:
    with lock:
        tickets.pop(request.cookies.get(COOKIE, ""), None)
        return {"message": "Sample data reset.", **start(response).view()}
