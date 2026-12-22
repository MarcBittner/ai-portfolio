from datetime import date
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import db, extracts

app = FastAPI(title="Campus Data Integration Desk")
INDEX = Path(__file__).with_name("static") / "index.html"
REJECTS = (
    "SELECT 'students' AS dataset, line, student_id, reason FROM desk.stage_student"
    " WHERE campus=%(k)s AND reason<>'' UNION ALL "
    "SELECT 'enrollments', line, student_id, reason FROM desk.stage_enrollment"
    " WHERE campus=%(k)s AND reason<>'' ORDER BY dataset DESC, line"
)


class FieldMap(BaseModel):
    field: str
    source_column: str


class Assignment(BaseModel):
    engineer: str


class TermMap(BaseModel):
    source_code: str
    term: str


def status(campus: dict) -> str:
    if campus["live"]:
        return "Live"
    if not campus["result"]:
        return "Not loaded"
    return "Ready for go-live" if all(x["ok"] for x in campus["result"]["checks"]) else "Blocked"


def campus_or_404(c, key: str) -> dict:
    row = c.execute("SELECT * FROM desk.campus WHERE key=%s", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Unknown campus")
    return row | {"status": status(row), "days_left": (row["go_live"] - date.today()).days}


def detail(key: str) -> dict:
    with db.connect() as c:
        campus = campus_or_404(c, key)
        fields, terms = db.mappings(c, key)
        engineers = [r["name"] for r in c.execute("SELECT name FROM desk.engineer ORDER BY name").fetchall()]
        rejects = c.execute(REJECTS, {"k": key}).fetchall()
    columns = [col for name in ("students", "enrollments") for col in extracts.read(key, name).columns]
    codes = extracts.read(key, "enrollments")[extracts.CAMPUSES[key]["columns"]["term"]].value_counts()
    reasons: dict[str, int] = {}
    for r in rejects:
        reasons[r["reason"]] = reasons.get(r["reason"], 0) + 1
    return campus | {
        "engineers": engineers,
        "fields": [{"field": f, "source_column": fields.get(f, "")}
                   for f in dict.fromkeys(f for fs in extracts.TARGET_FIELDS.values() for f in fs)],
        "columns": list(dict.fromkeys(columns)),
        "terms": [{"source_code": code, "rows": int(n), "term": terms.get(code, "")}
                  for code, n in sorted(codes.items())],
        "term_choices": extracts.TERMS,
        "reasons": sorted(reasons.items(), key=lambda kv: -kv[1]),
        "rejects": rejects[:50],
        "reject_total": len(rejects),
    }


@app.get("/")
def index() -> FileResponse:
    return FileResponse(INDEX)


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM desk.campus LIMIT 1")
    return {"status": "ok"}


@app.get("/api/portfolio")
def portfolio() -> dict:
    with db.connect() as c:
        keys = [r["key"] for r in c.execute("SELECT key FROM desk.campus ORDER BY go_live").fetchall()]
        campuses = [campus_or_404(c, key) for key in keys]
        # Capacity counts the hours due in the next two weeks against two weeks of each engineer's time.
        team = c.execute(
            "SELECT e.name, e.hours_per_week * 2 AS available, coalesce(sum(c.hours_left) FILTER "
            "(WHERE NOT c.live AND c.go_live <= current_date + 14), 0) AS due, count(c.key) AS campuses "
            "FROM desk.engineer e LEFT JOIN desk.campus c ON c.engineer = e.name "
            "GROUP BY e.name ORDER BY due DESC, e.name").fetchall()
    return {"campuses": [{k: v for k, v in x.items() if k != "result"} for x in campuses], "team": team}


@app.get("/api/campuses/{key}")
def campus(key: str) -> dict:
    return detail(key)


@app.post("/api/campuses/{key}/load")
def load(key: str) -> dict:
    with db.connect() as c:
        campus_or_404(c, key)
    db.run_load(key)
    return detail(key)


@app.put("/api/campuses/{key}/field-map")
def set_field(key: str, body: FieldMap) -> dict:
    known = {f for fs in extracts.TARGET_FIELDS.values() for f in fs}
    with db.connect() as c:
        campus_or_404(c, key)
        columns = {col for n in extracts.TARGET_FIELDS for col in extracts.read(key, n).columns}
        if body.field not in known or (body.source_column and body.source_column not in columns):
            raise HTTPException(422, "Unknown field or column")
        c.execute("DELETE FROM desk.field_map WHERE campus=%s AND field=%s", (key, body.field))
        if body.source_column:
            c.execute("INSERT INTO desk.field_map VALUES (%s,%s,%s)", (key, body.field, body.source_column))
        # A changed mapping makes the last load's checks stale.
        c.execute("UPDATE desk.campus SET result=NULL, live=false WHERE key=%s", (key,))
    return detail(key)


@app.put("/api/campuses/{key}/term-map")
def set_term(key: str, body: TermMap) -> dict:
    with db.connect() as c:
        campus_or_404(c, key)
        codes = set(extracts.read(key, "enrollments")[extracts.CAMPUSES[key]["columns"]["term"]])
        if body.source_code not in codes or (body.term and body.term not in extracts.TERMS):
            raise HTTPException(422, "Unknown term code")
        c.execute("DELETE FROM desk.term_map WHERE campus=%s AND source_code=%s", (key, body.source_code))
        if body.term:
            c.execute("INSERT INTO desk.term_map VALUES (%s,%s,%s)", (key, body.source_code, body.term))
        c.execute("UPDATE desk.campus SET result=NULL, live=false WHERE key=%s", (key,))
    return detail(key)


@app.put("/api/campuses/{key}/engineer")
def assign(key: str, body: Assignment) -> dict:
    with db.connect() as c:
        campus_or_404(c, key)
        if not c.execute("SELECT 1 FROM desk.engineer WHERE name=%s", (body.engineer,)).fetchone():
            raise HTTPException(422, "Unknown engineer")
        c.execute("UPDATE desk.campus SET engineer=%s WHERE key=%s", (body.engineer, key))
    return detail(key)


@app.post("/api/campuses/{key}/go-live")
def go_live(key: str) -> dict:
    with db.connect() as c:
        row = c.execute("SELECT * FROM desk.campus WHERE key=%s FOR UPDATE", (key,)).fetchone()
        if not row:
            raise HTTPException(404, "Unknown campus")
        if status(row) not in ("Ready for go-live", "Live"):
            raise HTTPException(409, "Go-live is blocked until every check passes on a current load")
        c.execute("UPDATE desk.campus SET live=true WHERE key=%s", (key,))
    return detail(key)


@app.get("/api/campuses/{key}/status-note", response_class=PlainTextResponse)
def status_note(key: str) -> str:
    d = detail(key)
    lines = [f"{d['name']}: {d['module']} integration from {d['sis']}",
             f"Status: {d['status']}. Go-live {d['go_live']} ({d['days_left']} days). Engineer: {d['engineer']}."]
    if not d["result"]:
        return "\n".join([*lines, "Next: run a load. The mapping changed since the last one."])
    for name, r in d["result"]["datasets"].items():
        lines.append(f"{name.title()}: {r['published']} of {r['source']} rows published, {r['rejected']} rejected.")
    failed = [f"- {x['check']}: {x['detail']}" for x in d["result"]["checks"] if not x["ok"]]
    lines += ["Blocking:", *failed] if failed else ["All go-live checks pass."]
    if d["reasons"]:
        lines.append("For the campus registrar's team to fix at source:")
        lines += [f"- {reason}: {n} rows" for reason, n in d["reasons"][:4]]
    return "\n".join(lines)


@app.get("/api/campuses/{key}/rejects.csv", response_class=PlainTextResponse)
def rejects_csv(key: str) -> PlainTextResponse:
    with db.connect() as c:
        campus_or_404(c, key)
        rows = c.execute(REJECTS, {"k": key}).fetchall()
    frame = pd.DataFrame(rows, columns=["dataset", "line", "student_id", "reason"])
    return PlainTextResponse(frame.to_csv(index=False), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{key}-rejects.csv"'})


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"status": "reset"}
