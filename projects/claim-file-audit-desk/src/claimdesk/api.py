import csv
import io
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, db

app = FastAPI(title="Claim file desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


class Contact(BaseModel):
    kind: Literal["client call", "client email", "carrier email"]
    note: str = Field(min_length=3, max_length=200)


class Finding(BaseModel):
    check_key: str
    outcome: Literal["system fix", "coaching item"]


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    claim_id: int | None = None


def one(c, claim_id: int) -> dict:
    row = c.execute("SELECT * FROM file_status WHERE id = %s", (claim_id,)).fetchone()
    if not row:
        raise HTTPException(404, "No such claim file")
    q = lambda sql: c.execute(sql, (claim_id,)).fetchall()
    row["checks"] = q("SELECT check_key, label, passed, evidence FROM file_checks WHERE claim_id = %s ORDER BY position")
    row["items"] = [r["item"] for r in q("SELECT item FROM file_items WHERE claim_id = %s")]
    row["log"] = q("SELECT kind, at, note FROM activity WHERE claim_id = %s ORDER BY at DESC, id DESC")
    row["findings"] = q("SELECT check_key, outcome FROM findings WHERE claim_id = %s")
    row["stages"] = c.execute("SELECT * FROM stages ORDER BY position").fetchall()
    return row


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM claims LIMIT 1")
    return {"status": "ok", "database": "postgresql"}


@app.get("/api/board")
def board() -> dict:
    with db.connect() as c:
        return {
            "scorecards": c.execute("SELECT * FROM scorecards ORDER BY level <> 'Department', pod, level DESC, name")
            .fetchall(),
            "files": c.execute("SELECT * FROM file_status ORDER BY stage = 7, overdue DESC, passed - total, ref")
            .fetchall(),
            "backlog": c.execute(
                """SELECT f.outcome, f.check_key, count(*)::int AS files, string_agg(c.ref, ', ' ORDER BY c.ref) AS refs
                   FROM findings f JOIN claims c ON c.id = f.claim_id
                   GROUP BY f.outcome, f.check_key ORDER BY f.outcome DESC, files DESC, f.check_key""").fetchall(),
        }


@app.get("/api/claims/{claim_id}")
def claim(claim_id: int) -> dict:
    with db.connect() as c:
        return one(c, claim_id)


@app.post("/api/claims/{claim_id}/items/{stage}")
def add_item(claim_id: int, stage: int) -> dict:
    with db.connect() as c:
        row = one(c, claim_id)
        item = next((s["exit_item"] for s in row["stages"] if s["position"] == stage), None)
        if not item:
            raise HTTPException(404, "No document for that stage")
        c.execute("INSERT INTO file_items VALUES (%s,%s,current_date) ON CONFLICT DO NOTHING", (claim_id, item))
        return one(c, claim_id)


@app.post("/api/claims/{claim_id}/advance")
def advance(claim_id: int) -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM claims WHERE id = %s FOR UPDATE", (claim_id,))
        row = one(c, claim_id)
        stage = row["stages"][row["stage"] - 1]
        if row["stage"] == len(row["stages"]):
            raise HTTPException(409, "This file is already settled")
        if stage["exit_item"] not in row["items"]:
            raise HTTPException(409, f"{stage['name']} cannot close: {stage['exit_item']} is not on file")
        nxt = row["stages"][row["stage"]]
        c.execute("""UPDATE claims SET stage = %s, stage_since = current_date,
                       submitted = CASE WHEN %s = 5 THEN current_date ELSE submitted END WHERE id = %s""",
                  (nxt["position"], nxt["position"], claim_id))
        c.execute("INSERT INTO activity (claim_id, kind, at, note) VALUES (%s,'stage',current_date,%s)",
                  (claim_id, f"{stage['name']} closed, handed to {nxt['owner_role']} for {nxt['name']}"))
        return one(c, claim_id)


@app.post("/api/claims/{claim_id}/contact")
def contact(claim_id: int, body: Contact) -> dict:
    with db.connect() as c:
        one(c, claim_id)
        c.execute("INSERT INTO activity (claim_id, kind, at, note) VALUES (%s,%s,current_date,%s)",
                  (claim_id, body.kind, body.note))
        return one(c, claim_id)


@app.post("/api/claims/{claim_id}/findings")
def finding(claim_id: int, body: Finding) -> dict:
    with db.connect() as c:
        row = one(c, claim_id)
        if not any(k["check_key"] == body.check_key and not k["passed"] for k in row["checks"]):
            raise HTTPException(409, "Only a failed check can be raised as a finding")
        c.execute("""INSERT INTO findings (claim_id, check_key, outcome, raised) VALUES (%s,%s,%s,current_date)
                     ON CONFLICT (claim_id, check_key) DO UPDATE SET outcome = EXCLUDED.outcome""",
                  (claim_id, body.check_key, body.outcome))
        return one(c, claim_id)


@app.post("/api/ask")
def ask(body: Question, request: Request) -> dict:
    with db.connect() as c:
        standards = c.execute("SELECT * FROM standards ORDER BY id").fetchall()
        facts = ""
        if body.claim_id is not None:
            row = one(c, body.claim_id)
            failed = "; ".join(f"{k['label']} ({k['evidence']})" for k in row["checks"] if not k["passed"])
            facts = (f"{row['ref']}, {row['peril']} loss, stage {row['stage_name']}, {row['age_days']} days since "
                     f"signing. Failed checks: {failed or 'none'}")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return ai.answer(body.question, facts, standards, visitor)


@app.get("/api/preread")
def preread() -> dict:
    with db.connect() as c:
        d = c.execute("SELECT * FROM scorecards WHERE level = 'Department'").fetchone()
        late = c.execute("SELECT ref, insured, stage_name, stage_days, sla_days FROM file_status WHERE overdue "
                         "ORDER BY stage_days - sla_days DESC").fetchall()
        failed = c.execute("SELECT label, count(*)::int AS n FROM file_checks WHERE NOT passed GROUP BY label "
                           "ORDER BY n DESC, label").fetchall()
        found = c.execute("SELECT outcome, count(*)::int AS n FROM findings GROUP BY outcome ORDER BY outcome").fetchall()
    lines = ["Weekly claims review: pre-read", "",
             f"45-day audit score: {d['audit_45_pct']}% (target 90%)",
             f"Submitted within 30 days: {d['submitted_30_pct']}%",
             f"Collected against submitted: {d['collected_pct']}%",
             f"Open files: {d['open_files']}, past a stage timer: {d['past_timer']}", "", "What the audits found"]
    lines += [f"- {f['label']}: {f['n']} file{'s' if f['n'] > 1 else ''}" for f in failed]
    lines += ["", "Files past their timer"]
    lines += [f"- {r['ref']} {r['insured']}: {r['stage_name']}, day {r['stage_days']} of {r['sla_days']}" for r in late]
    lines += ["", "Raised so far: " + (", ".join(f"{f['n']} {f['outcome']}" for f in found) or "nothing yet")]
    return {"text": "\n".join(lines)}


@app.get("/api/scorecards.csv")
def scorecards_csv() -> Response:
    with db.connect() as c:
        rows = c.execute("SELECT * FROM scorecards ORDER BY level, pod, name").fetchall()
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"content-disposition": 'attachment; filename="claim-scorecards.csv"'})


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
