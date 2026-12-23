import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, db, rules

app = FastAPI(title="Delivery commitment board")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


class Move(BaseModel):
    source: str
    target: str


class Renegotiation(BaseModel):
    due_week: int = Field(ge=1, le=26)
    reason: str = Field(min_length=5, max_length=200)


class Owner(BaseModel):
    person_id: int


class Goal(BaseModel):
    goal: str = Field(min_length=10, max_length=160)


def load(c) -> dict:
    teams = c.execute("SELECT name, engineers FROM teams ORDER BY name").fetchall()
    commitments = c.execute("SELECT * FROM commitments ORDER BY due_week, id").fetchall()
    needs: dict[int, list[int]] = {}
    for d in c.execute("SELECT commitment_id, needs_id FROM dependencies").fetchall():
        needs.setdefault(d["commitment_id"], []).append(d["needs_id"])
    plan = rules.forecast(commitments, {t["name"]: t["engineers"] for t in teams}, needs)
    for row in commitments:
        row.update(plan[row["id"]])
        row["late_notice"] = row["notice_weeks"] is not None and row["notice_weeks"] < rules.NOTICE
    systems = c.execute("""SELECT s.id, s.name, s.team, s.owner_id, p.name AS owner, s.docs_age_days
                           FROM systems s LEFT JOIN people p ON p.id = s.owner_id ORDER BY s.id""").fetchall()
    for s in systems:
        s["stale"] = s["docs_age_days"] > rules.DOCS_MAX_AGE
    people = c.execute("SELECT * FROM people ORDER BY id").fetchall()
    return {"now": rules.NOW, "quarter_weeks": rules.QUARTER, "teams": teams, "commitments": commitments,
            "systems": systems, "people": people,
            "totals": {"will_miss": sum(x["status"] == "Will miss" for x in commitments),
                       "at_risk": sum(x["status"] == "At risk" for x in commitments),
                       "unowned": sum(s["owner_id"] is None for s in systems),
                       "no_goal": sum(not p["goal"] for p in people)}}


def one(c, commitment_id: int) -> dict:
    found = next((x for x in load(c)["commitments"] if x["id"] == commitment_id), None)
    if not found:
        raise HTTPException(404, "No such commitment")
    return found


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM commitments LIMIT 1")
    return {"status": "ok", "database": "postgresql"}


@app.get("/api/board")
def board() -> dict:
    with db.connect() as c:
        return load(c)


@app.post("/api/staffing/move")
def move(m: Move) -> dict:
    if m.source == m.target:
        raise HTTPException(409, "Pick two different teams")
    with db.connect() as c:
        found = c.execute("SELECT name, engineers FROM teams WHERE name IN (%s, %s) FOR UPDATE",
                          (m.source, m.target)).fetchall()
        if len(found) != 2:
            raise HTTPException(404, "No such team")
        if next(t for t in found if t["name"] == m.source)["engineers"] <= 1:
            raise HTTPException(409, f"{m.source} has only one engineer left")
        c.execute("UPDATE teams SET engineers = engineers - 1 WHERE name = %s", (m.source,))
        c.execute("UPDATE teams SET engineers = engineers + 1 WHERE name = %s", (m.target,))
        return load(c)


@app.post("/api/commitments/{commitment_id}/renegotiate")
def renegotiate(commitment_id: int, body: Renegotiation) -> dict:
    with db.connect() as c:
        item = one(c, commitment_id)
        if body.due_week <= item["due_week"]:
            raise HTTPException(409, f"The new week must be later than week {item['due_week']}")
        if body.due_week < item["week"]:
            raise HTTPException(409, f"Week {body.due_week} would miss again: the forecast is week {item['week']}")
        c.execute("""UPDATE commitments SET original_due = COALESCE(original_due, due_week),
                     notice_weeks = due_week - %s, due_week = %s, reason = %s WHERE id = %s""",
                  (rules.NOW, body.due_week, body.reason.strip(), commitment_id))
        return load(c)


@app.post("/api/commitments/{commitment_id}/notice")
def draft(commitment_id: int, request: Request) -> dict:
    with db.connect() as c:
        item = one(c, commitment_id)
    if item["original_due"] is not None and item["week"] <= item["due_week"]:
        old, new, reason = item["original_due"], item["due_week"], item["reason"]
    elif item["status"] == "Will miss":
        old, new, reason = item["due_week"], item["week"], item["cause"].split(", forecast")[0].replace("Waits on", "it waits on")
    else:
        raise HTTPException(409, "This commitment keeps its date, so there is nothing to announce")
    visitor = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "")
    return ai.notice(item["title"], item["outcome"], old, new, reason, visitor)


@app.post("/api/systems/{system_id}/owner")
def set_owner(system_id: int, body: Owner) -> dict:
    with db.connect() as c:
        row = c.execute("""UPDATE systems s SET owner_id = p.id FROM people p
                           WHERE s.id = %s AND p.id = %s AND p.team = s.team RETURNING s.id""",
                        (system_id, body.person_id)).fetchone()
        if not row:
            raise HTTPException(409, "The owner must be someone on the team that runs the system")
        return load(c)


@app.post("/api/people/{person_id}/goal")
def set_goal(person_id: int, body: Goal) -> dict:
    goal = body.goal.strip()
    if len(goal) < 10:
        raise HTTPException(422, "Write a goal of at least 10 characters")
    with db.connect() as c:
        if not c.execute("UPDATE people SET goal = %s WHERE id = %s RETURNING id", (goal, person_id)).fetchone():
            raise HTTPException(404, "No such person")
        return load(c)


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return board()


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
