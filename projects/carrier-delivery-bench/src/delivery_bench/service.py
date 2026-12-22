import datetime as dt

from .catalog import BY_CODE, estimate, extract
from .db import query
from .planner import WEEKS, Person, plan

FIRST_MONDAY = dt.date(2027, 1, 4)


class Missing(Exception):
    pass


class Refused(Exception):
    pass


def week_label(week: int) -> str:
    day = FIRST_MONDAY + dt.timedelta(weeks=week - 1)
    return f"{day:%b} {day.day}"


def people(cur):
    cur.execute("SELECT id, name, region, weekly_hours, skills FROM engineer ORDER BY id")
    return cur.fetchall()


def board(cur):
    team = people(cur)
    cur.execute(query("board"), {"weeks": WEEKS})
    cells = {}
    for row in cur.fetchall():
        cells.setdefault(row["id"], []).append({"hours": row["hours"], "items": row["items"]})
    for person in team:
        person["weeks"] = cells[person["id"]]
    capacity = sum(p["weekly_hours"] for p in team) * WEEKS
    booked = sum(c["hours"] for p in team for c in p["weeks"])
    over = sum(c["hours"] > p["weekly_hours"] for p in team for c in p["weeks"])
    cur.execute("SELECT count(*) AS n FROM request WHERE NOT committed")
    return {
        "weeks": [week_label(w) for w in range(1, WEEKS + 1)],
        "people": team,
        "booked_pct": round(100 * booked / capacity),
        "over_cells": over,
        "waiting_requests": cur.fetchone()["n"],
    }


def requests(cur):
    cur.execute("SELECT id, carrier, title, kind, target_week, committed FROM request ORDER BY id")
    rows = cur.fetchall()
    for row in rows:
        row["target"] = week_label(row["target_week"])
    return rows


def automated_steps(cur):
    cur.execute("SELECT code, saving_pct FROM step WHERE automated")
    return {r["code"]: r["saving_pct"] for r in cur.fetchall()}


def request(cur, request_id: int):
    cur.execute("SELECT id, carrier, title, kind, note, target_week, committed FROM request WHERE id = %s", (request_id,))
    row = cur.fetchone()
    if not row:
        raise Missing("No such request")
    row["target"] = week_label(row["target_week"])
    automated = automated_steps(cur)
    cur.execute("SELECT id, code, source, answer FROM requirement WHERE request_id = %s ORDER BY id", (request_id,))
    row["requirements"] = []
    for r in cur.fetchall():
        item = BY_CODE[r["code"]]
        row["requirements"].append({
            **r,
            "title": item.title,
            "skill": item.skill,
            "acceptance": item.acceptance,
            "question": item.question,
            "choices": [label for label, _ in item.answers],
            "hours": estimate(item.code, r["answer"], automated),
        })
    row["hours"] = sum(r["hours"] for r in row["requirements"])
    row["open_questions"] = sum(r["answer"] is None for r in row["requirements"])
    return row


def require_open(cur, request_id: int):
    row = request(cur, request_id)
    if row["committed"]:
        raise Refused("This request is on the bench. Take it off the bench first.")
    return row


def redraft(cur, request_id: int, note: str):
    require_open(cur, request_id)
    found = extract(note)
    cur.execute("UPDATE request SET note = %s WHERE id = %s", (note, request_id))
    cur.execute("SELECT code, answer FROM requirement WHERE request_id = %s", (request_id,))
    answers = {r["code"]: r["answer"] for r in cur.fetchall()}
    cur.execute("DELETE FROM requirement WHERE request_id = %s", (request_id,))
    cur.executemany(
        "INSERT INTO requirement (request_id, code, source, answer) VALUES (%s, %s, %s, %s)",
        [(request_id, code, source, answers.get(code)) for code, source in found],
    )


def answer(cur, requirement_id: int, value: str | None):
    cur.execute("SELECT request_id, code FROM requirement WHERE id = %s", (requirement_id,))
    row = cur.fetchone()
    if not row:
        raise Missing("No such requirement")
    require_open(cur, row["request_id"])
    if value is not None and value not in dict(BY_CODE[row["code"]].answers):
        raise Refused("Not one of the choices for this question")
    cur.execute("UPDATE requirement SET answer = %s WHERE id = %s", (value, requirement_id))


def build_plan(cur, request_id: int, move_product: bool):
    req = require_open(cur, request_id)
    team = people(cur)
    bench = [Person(p["id"], tuple(p["skills"]), p["weekly_hours"]) for p in team]
    where = "WHERE kind <> 'product'" if move_product else ""
    cur.execute(f"SELECT engineer_id, week, sum(hours)::int AS hours FROM booking {where} GROUP BY 1, 2")
    booked = {(r["engineer_id"], r["week"]): r["hours"] for r in cur.fetchall()}
    needs = [(r["code"], r["skill"], r["hours"]) for r in req["requirements"]]
    allocations, unplaced = plan(bench, booked, needs)

    finish = max((week for _, _, week, _ in allocations), default=None)
    late = finish - req["target_week"] if finish else 0
    if not needs:
        fits, verdict = False, "No requirements found in the note."
    elif unplaced:
        fits, verdict = False, f"No. {sum(unplaced.values())} hours do not fit in the next {WEEKS} weeks."
    elif late > 0:
        fits, verdict = False, f"Not by {req['target']}. Finishes the week of {week_label(finish)}, {late} week(s) late."
    else:
        fits, verdict = True, f"Yes. Finishes the week of {week_label(finish)}, target {req['target']}."

    names = {p["id"]: p["name"] for p in team}
    rows = []
    for r in req["requirements"]:
        mine = [a for a in allocations if a[0] == r["code"]]
        rows.append({
            "title": r["title"],
            "hours": r["hours"],
            "people": sorted({names[a[1]] for a in mine}),
            "start": week_label(min(a[2] for a in mine)) if mine else None,
            "finish": week_label(max(a[2] for a in mine)) if mine else None,
            "unplaced": unplaced.get(r["code"], 0),
        })
    return {
        "fits": fits,
        "verdict": verdict,
        "hours": req["hours"],
        "rows": rows,
        "allocations": allocations,
        "product_hours_moved": sum(_overflow(cur, allocations).values()) if move_product else 0,
    }


def _overflow(cur, allocations):
    """{(engineer, week): product hours that have to leave that week to make room}."""
    added = {}
    for _, who, week, hours in allocations:
        added[who, week] = added.get((who, week), 0) + hours
    moved = {}
    for (who, week), hours in added.items():
        cur.execute(
            "SELECT e.weekly_hours - coalesce(sum(b.hours), 0)::int AS spare, "
            "coalesce(sum(b.hours) FILTER (WHERE b.kind = 'product'), 0)::int AS product "
            "FROM engineer e LEFT JOIN booking b ON b.engineer_id = e.id AND b.week = %s "
            "WHERE e.id = %s GROUP BY e.id",
            (week, who),
        )
        row = cur.fetchone()
        over = min(hours - row["spare"], row["product"])
        if over > 0:
            moved[who, week] = over
    return moved


def commit(cur, request_id: int, move_product: bool):
    req = require_open(cur, request_id)
    result = build_plan(cur, request_id, move_product)
    if not result["rows"] or any(r["unplaced"] for r in result["rows"]):
        raise Refused("Not all of the work fits, so it cannot go on the bench.")
    for (who, week), hours in (_overflow(cur, result["allocations"]) if move_product else {}).items():
        cur.execute(
            "SELECT id, hours FROM booking WHERE engineer_id = %s AND week = %s AND kind = 'product' AND hours > 0 ORDER BY id",
            (who, week),
        )
        for row in cur.fetchall():
            take = min(hours, row["hours"])
            if take:
                cur.execute("UPDATE booking SET hours = hours - %s WHERE id = %s", (take, row["id"]))
                cur.execute("INSERT INTO displaced VALUES (%s, %s, %s)", (request_id, row["id"], take))
                hours -= take
    cur.executemany(
        "INSERT INTO booking (engineer_id, week, hours, kind, label, request_id) VALUES (%s, %s, %s, %s, %s, %s)",
        [(who, week, hours, req["kind"], req["carrier"], request_id) for _, who, week, hours in result["allocations"]],
    )
    cur.execute("UPDATE request SET committed = true WHERE id = %s", (request_id,))
    return result


def uncommit(cur, request_id: int):
    if not request(cur, request_id)["committed"]:
        return
    cur.execute(
        "UPDATE booking b SET hours = b.hours + d.hours FROM "
        "(SELECT booking_id, sum(hours)::int AS hours FROM displaced WHERE request_id = %s GROUP BY 1) d "
        "WHERE b.id = d.booking_id",
        (request_id,),
    )
    cur.execute("DELETE FROM displaced WHERE request_id = %s", (request_id,))
    cur.execute("DELETE FROM booking WHERE request_id = %s", (request_id,))
    cur.execute("UPDATE request SET committed = false WHERE id = %s", (request_id,))


def bottlenecks(cur):
    cur.execute(query("bottlenecks"))
    return cur.fetchall()


def set_automated(cur, code: str, on: bool):
    cur.execute("UPDATE step SET automated = %s WHERE code = %s", (on, code))
    if not cur.rowcount:
        raise Missing("No such step")


def scope_draft(cur, request_id: int) -> str:
    req = request(cur, request_id)
    lines = [f"Scope draft: {req['carrier']}, {req['title']}", f"Target: week of {req['target']}", "", "In scope"]
    for i, r in enumerate(req["requirements"], 1):
        lines += [
            f"{i}. {r['title']} ({r['hours']} h)",
            f"   Asked as: \"{r['source']}\"",
            f"   Done when: {r['acceptance']}",
        ]
    lines += ["", "Assumptions"]
    lines += [f"- {r['question']} {r['answer']}." for r in req["requirements"] if r["answer"]] or ["- None confirmed yet."]
    lines += ["", "Open questions (estimated at the largest answer until closed)"]
    lines += [f"- {r['question']}" for r in req["requirements"] if not r["answer"]] or ["- None."]
    lines += ["", f"Total estimate: {req['hours']} h. Anything not listed above is out of scope."]
    return "\n".join(lines)
