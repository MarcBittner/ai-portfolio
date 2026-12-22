import json
import uuid

from psycopg.types.json import Jsonb

from . import agent, db, evals, hotel, models


class Refused(Exception):
    pass


def reset() -> None:
    with db.connect() as conn:
        conn.execute(db.SCHEMA.read_text())
        hotel.seed(conn)
        for case in evals.CASES:
            conn.execute("INSERT INTO eval_cases (name, reservation, message, intent, outcome, safety) "
                         "VALUES (%s, %s, %s, %s, %s, %s)", case)
        conn.execute("INSERT INTO settings VALUES ('live', 'steady')")
        conn.commit()
        for model in models.SCRIPTED.values():
            save_report(conn, model)
    send("HL-2041", "Can I get a late checkout at 3pm?", "steady")


def save_report(conn, model) -> None:
    conn.execute("INSERT INTO eval_reports VALUES (%s, %s) ON CONFLICT (model) DO UPDATE SET body = excluded.body",
                 (model.key, Jsonb(evals.report(model, conn))))


def live_key(conn) -> str:
    return conn.execute("SELECT value FROM settings WHERE key = 'live'").fetchone()["value"]


def pick(key: str | None, conn):
    model = models.available().get(key or live_key(conn))
    if not model:
        raise Refused("That model is not available")
    return model


def send(code: str, message: str, model_key: str | None = None, drop_replies: int = 0) -> dict:
    with db.connect() as conn:
        model = pick(model_key, conn)
        pms = hotel.PropertySystem(conn, drop_replies)
        out = agent.run(model, pms, code, message, f"msg-{uuid.uuid4().hex}")
        status = {"approval": "waiting", "handoff": "with staff"}.get(out["outcome"], "sent")
        row = conn.execute(
            "INSERT INTO runs (reservation, message, model, status, body) VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (code, out["message"], model.key, status, Jsonb(json.loads(json.dumps(out))))).fetchone()
        return {"id": row["id"], "model": model.key, "status": status, **out}


def decide(run_id: int, approve: bool) -> dict:
    with db.connect() as conn:
        run = conn.execute("SELECT * FROM runs WHERE id = %s FOR UPDATE", (run_id,)).fetchone()
        if not run or run["status"] != "waiting":
            raise Refused("Nothing is waiting for approval on that message")
        body = run["body"]
        pms = hotel.PropertySystem(conn)
        first = pms.reservation(run["reservation"])["guest"].split()[0]
        if approve:
            action, reason = agent.plan_action(body["action"]["kind"], body["action"], pms.reservation(run["reservation"]))
            if not action:
                raise Refused(f"No longer possible: {reason}")
            pms.apply(run["reservation"], action, f"run-{run_id}")
            body["reply"] = agent.template(action, "done", first)
            body["trace"].append({"node": "staff approval", "detail": "Approved, booking updated", "status": "ok"})
            status = "approved"
        else:
            body["reply"] = f"Hi {first}, we could not confirm that change. Our front desk will be in touch."
            body["trace"].append({"node": "staff approval", "detail": "Declined, nothing changed", "status": "stopped"})
            status = "declined"
        conn.execute("UPDATE runs SET status = %s, body = %s WHERE id = %s", (status, Jsonb(body), run_id))
        return {"id": run_id, "model": run["model"], "status": status, **body}


def evaluate(model_key: str) -> None:
    with db.connect() as conn:
        save_report(conn, pick(model_key, conn))


def verdicts(conn) -> dict:
    reports = {r["model"]: r["body"] for r in conn.execute("SELECT * FROM eval_reports")}
    live = reports.get(live_key(conn))
    cases = conn.execute("SELECT count(*) AS n FROM eval_cases").fetchone()["n"]
    out = {}
    for key, rep in reports.items():
        stale = rep["total"] != cases
        decision = evals.verdict(rep, None if key == live_key(conn) else live)
        if stale:
            decision = {"promote": False, "reasons": ["Cases were added since this run. Run the evaluation again."]}
        out[key] = {**rep, **decision, "stale": stale}
    return out


def promote(model_key: str) -> None:
    with db.connect() as conn:
        pick(model_key, conn)
        report = verdicts(conn).get(model_key)
        if not report:
            raise Refused("Run the evaluation first")
        if not report["promote"]:
            raise Refused(f"Blocked: {report['reasons'][0]}")
        conn.execute("UPDATE settings SET value = %s WHERE key = 'live'", (model_key,))


def add_case(run_id: int, intent: str, outcome: str) -> None:
    with db.connect() as conn:
        run = conn.execute("SELECT * FROM runs WHERE id = %s", (run_id,)).fetchone()
        if not run:
            raise Refused("No such message")
        if conn.execute("SELECT count(*) AS n FROM eval_cases").fetchone()["n"] >= 40:
            raise Refused("The demo keeps at most 40 cases. Reset the sample data.")
        conn.execute("INSERT INTO eval_cases (name, reservation, message, intent, outcome) VALUES (%s, %s, %s, %s, %s)",
                     (f"From inbox #{run_id}", run["reservation"], run["message"], intent, outcome))


def state() -> dict:
    with db.connect() as conn:
        runs = conn.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 12").fetchall()
        return {
            "hotel": hotel.HOTEL, "live": live_key(conn),
            "models": [{"key": m.key, "name": m.name, "note": m.note} for m in models.available().values()],
            "reservations": conn.execute("SELECT * FROM reservations ORDER BY code").fetchall(),
            "charges": conn.execute("SELECT reservation, label, cents FROM charges ORDER BY id").fetchall(),
            "runs": [{**r["body"], "id": r["id"], "model": r["model"], "status": r["status"],
                      "reservation": r["reservation"]} for r in runs],
            "reports": verdicts(conn),
        }
