"""The page's API. Each visitor gets a cookie, six tools of their own and their own record of runs."""

import os
import secrets
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import httpx
from fastapi import Cookie, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data, plan, runner
from .tools_server import Tenant, Tools

SESSIONS_MAX = 300
STATIC = Path(__file__).parent / "static"


class Session(Tenant):
    def __init__(self):
        super().__init__()
        self.busy = threading.Lock()
        self.moves = {}


class Sessions:
    def __init__(self):
        self._all = OrderedDict()
        self._lock = threading.Lock()

    def get(self, sid):
        with self._lock:
            session = self._all.get(sid)
            if session:
                self._all.move_to_end(sid)
            return session

    def put(self, sid):
        with self._lock:
            self._all[sid] = session = Session()
            while len(self._all) > SESSIONS_MAX:
                self._all.popitem(last=False)
            return session


sessions = Sessions()
tools = Tools(sessions)
http = httpx.Client(timeout=3, trust_env=False)


@asynccontextmanager
async def lifespan(app):
    tools.start()
    yield
    tools.stop()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def visitor(sid, response):
    session = sessions.get(sid) if sid else None
    if session is None:
        sid = secrets.token_urlsafe(18)
        session = sessions.put(sid)
        response.set_cookie("sid", sid, httponly=True, samesite="lax")
    return sid, session


def known(person_id):
    if person_id not in data.PEOPLE:
        raise HTTPException(404, "There is no such person in the sample data.")


def current_plan(session, sid, person_id, decisions):
    """The plan is frozen once a run starts, so a run that stopped resumes the same list."""
    move = session.moves.get(person_id)
    if move:
        return move, move["held"], move["plan"], move["decisions"]
    held, _ = runner.holdings(runner.tool_clients(http, tools, sid), person_id)
    try:
        made = plan.build(person_id, held, decisions)
    except plan.Refused as refused:
        raise HTTPException(409, str(refused)) from refused
    except KeyError as unknown:
        raise HTTPException(422, "That answer does not belong to an open question for this person.") from unknown
    made["new_tools"] = sorted(plan.seats(held, made, {})[0])
    return None, held, made, decisions


def view(session, sid, person_id, decisions):
    person = data.PEOPLE[person_id]
    move, held_before, made, decisions = current_plan(session, sid, person_id, decisions)
    clients = runner.tool_clients(http, tools, sid)
    held, accounts = runner.holdings(clients, person_id)
    shown = {key: [dict(line) for line in made[key]] for key in ("take", "give", "ask", "stays")}
    plan.mark_seats(held_before, shown, decisions)
    run = {"state": "new", "steps": [], "message": None}
    if move:
        run = {"state": move["state"], "steps": move["steps"], "message": move["message"]}
    names = [data.username(person_id), f"u-{person_id}", f"u-{data.username(person_id).split('@')[0]}"]
    return {
        **shown,
        "money": plan.money(held_before, made, decisions),
        "answers": decisions,
        "run": run,
        "audit": move["audit"] if move else [],
        "tools": [
            {
                "key": key,
                "name": name,
                "price": price,
                "account": {True: "open", False: "closed", None: "none"}[accounts[key]],
                "rights": [{"key": r.split(":")[1], "name": data.RIGHTS[r], "new": r not in held_before}
                           for r in data.RIGHTS if r in held and data.tool_of(r) == key],
                "removed": [data.RIGHTS[r] for r in data.RIGHTS
                            if r in held_before - held and data.tool_of(r) == key],
            }
            for key, (name, price) in data.TOOLS.items()
        ],
        "writes": [
            {"tool": data.TOOLS[w["tool"]][0], "action": _plain(w, person["name"]), "status": w["status"]}
            for w in session.writes
            if any(n in w["action"] for n in names)
        ],
    }


def _plain(write, name):
    """A request in words, without the ids the tools use."""
    action = write["action"]
    for right, label in data.RIGHTS.items():
        gid = f"g-{right.replace(':', '-')} "
        if action.startswith(gid):
            verb = "add to" if "'op': 'add'" in action else "remove from"
            return f"PATCH group: {verb} “{label}”"
    if action.startswith("create account"):
        return f"POST user: open an account for {name}"
    return f"PATCH user: {'open' if 'True' in action else 'close'} the account"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/api/people")
def people():
    return {
        "monday": data.week_date(data.MONDAY),
        "handover_end": data.week_date(data.HANDOVER_END),
        "handover_days": data.HANDOVER_DAYS,
        "people": [{"id": key, "name": p["name"], "old": p["old"], "new": p["new"], "lead": p["lead"]}
                   for key, p in data.PEOPLE.items()],
    }


@app.get("/api/plan")
def read_plan(response: Response, person: str, answers: str = "", sid: str | None = Cookie(default=None)):
    known(person)
    if len(answers) > 300:
        raise HTTPException(422, "Too long.")
    decisions = {}
    for pair in filter(None, answers.split(",")):
        right, _, answer = pair.partition("=")
        if answer not in ("take", "keep"):
            raise HTTPException(422, "An answer is take or keep.")
        decisions[right] = answer
    sid, session = visitor(sid, response)
    with session.busy:
        try:
            return view(session, sid, person, decisions)
        except runner.Stop as stop:
            raise HTTPException(424, str(stop)) from stop


class Do(BaseModel):
    person: str = Field(max_length=20)
    step: Literal["monday", "end"]
    decisions: dict[str, Literal["take", "keep"]] = Field(default_factory=dict, max_length=5)
    practice_failure: bool = False


@app.post("/api/do")
def do(body: Do, response: Response, sid: str | None = Cookie(default=None)):
    known(body.person)
    sid, session = visitor(sid, response)
    with session.busy:
        try:
            advance(session, sid, body)
            return view(session, sid, body.person, {})
        except runner.Stop as stop:
            raise HTTPException(424, str(stop)) from stop


def advance(session, sid, body):
    move, held, made, decisions = current_plan(session, sid, body.person, body.decisions)
    state = move["state"] if move else "new"
    expected = {"new": "monday", "stopped": move["phase"] if move else None, "handover": "end"}.get(state)
    if body.step != expected:
        raise HTTPException(409, "That step is already done or not due yet. Reload the page.")
    if move is None:
        open_questions = {line["right_key"] for line in made["ask"]}
        if open_questions - set(decisions):
            raise HTTPException(409, "Answer every open question first.")
        move = {"held": held, "plan": made, "decisions": dict(decisions), "audit": []}

    steps = (runner.monday_steps(made) if body.step == "monday" else runner.end_steps(made, decisions))
    # A new practice failure hits the write in the middle of this run, and only once.
    if state == "new" and body.practice_failure:
        session.fail_at = session.attempts + (len(steps) + 1) // 2
    stays_open = {data.tool_of(line["right_key"]) for line in made["give"]}
    results, message = runner.run(steps, runner.tool_clients(http, tools, sid), body.person, stays_open)
    session.fail_at = None

    earlier = {(r["kind"], r["right_key"]) for r in move.get("steps", []) if r["status"] in ("done", "already done")}
    for result in results:
        changed = result["status"] == "done" or (
            result["status"] == "already done" and (result["kind"], result["right_key"]) not in earlier)
        if changed and result["kind"] != "account":
            record(move, body.person, result["right_key"], result["kind"])
    if message:
        move.update(state="stopped", phase=body.step, steps=results,
                    message=f"Stopped. {message} What is marked done stays done. The rest was not sent.")
    else:
        move.update(state="handover" if body.step == "monday" else "done", phase=body.step, steps=results,
                    message=None)
        if body.step == "monday":
            for line in made["ask"]:
                if decisions[line["right_key"]] == "keep":
                    record(move, body.person, line["right_key"], "keep")
    session.moves[body.person] = move


def record(move, person_id, right, kind):
    """One line for the auditor: who had what, from when, until when, why, approved by whom."""
    person = data.PEOPLE[person_id]
    grant = person["by_hand"].get(right)
    monday, end = data.long_date(data.MONDAY), data.long_date(data.HANDOVER_END)
    row = {"person": person["name"], "right_key": right, "right": data.RIGHTS[right],
           "tool": data.TOOLS[data.tool_of(right)][0]}
    open_line = next((line for line in move["plan"]["ask"] if line["right_key"] == right), None)
    if kind == "add":
        team = "everyone" if right in data.EVERYONE else person["new"]
        row.update(had_from=monday, until="while in " + person["new"], why=f"Move to {person['new']}",
                   approved_by=f"Team rule: {team}")
    else:
        if grant:
            had_from, source = data.long_date(grant[1]), f"given by hand by {grant[0]}"
        elif right in data.TEAMS[person["old"]] or right in data.EVERYONE:
            had_from, source = data.long_date(person["joined"]), f"rule for {person['old']}"
        else:
            had_from, source = "not recorded", "nobody wrote down who gave it"
        if kind == "keep":
            row.update(had_from=had_from, until=f"review on {end}", why=f"Kept after the move; {source}",
                       approved_by=person["lead"])
        else:
            line = next(x for x in move["plan"]["take"] + move["plan"]["ask"] if x["right_key"] == right)
            row.update(had_from=had_from, until=monday if line["rule"] else end,
                       why=f"Move to {person['new']}; {source}" + ("; forbidden pair" if line["rule"] else ""),
                       approved_by=person["lead"] if open_line else f"Team rule: {person['new']}")
    move["audit"].append(row)


@app.post("/api/reset")
def reset(request: Request, response: Response, sid: str | None = Cookie(default=None)):
    session = sessions.get(sid) if sid else None
    if session is None:
        visitor(None, response)
    else:
        with session.busy:
            Tenant.__init__(session)
            session.moves = {}
    return {"ok": True}


def serve():
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))


if __name__ == "__main__":
    serve()
