"""Runs the pipeline definition: dependsOn order, retry, one transaction, watermark moved last."""

import json
from pathlib import Path

HERE = Path(__file__).parent
ACTIVITIES = json.loads((HERE / "pipeline" / "pl_nightly_load.json").read_text())["properties"]["activities"]
KEYS = {"ticket": "ticket_id", "pos_sale": "sale_id"}
NAMES = {"ticket": "ticketing", "pos_sale": "point of sale"}
ALERT_TO = "data on-call"


class LoadError(Exception):
    pass


def sql(name):
    return (HERE / "sql" / name).read_text()


def copy(db, source, run_id, fault):
    if source == "ticket" and fault == "ticketing_down":
        raise LoadError("Ticketing system did not answer (simulated timeout)")
    limit = "LIMIT 0" if source == "pos_sale" and fault == "pos_empty" else ""
    return db.execute(
        f"INSERT INTO bronze.{source} SELECT *, {int(run_id)} FROM src.{source} "
        f"WHERE row_version > (SELECT row_version FROM ops.watermark WHERE source = ?) ORDER BY row_version {limit}",
        [source],
    ).fetchone()[0]


def check_day(db, sources, run_date):
    for source in sources:
        rows = db.execute(f"SELECT COUNT(*) FROM silver.{source} WHERE business_date = ?", [run_date]).fetchone()[0]
        if not rows:
            raise LoadError(f"The {NAMES[source]} load finished but brought no rows for {run_date}")


def advance(db):
    for source in KEYS:
        db.execute(
            f"UPDATE ops.watermark SET row_version = COALESCE((SELECT MAX(row_version) FROM silver.{source}), 0) WHERE source = ?",
            [source],
        )


def execute(db, activity, run_id, run_date, fault):
    props = activity["typeProperties"]
    if activity["type"] == "Copy":
        return copy(db, props["source"], run_id, fault)
    if activity["type"] == "Validation":
        check_day(db, props["sources"], run_date)
    elif activity["name"].startswith("Merge"):
        return db.execute(sql(props["script"]), {"run_id": run_id}).fetchone()[0]
    elif activity["name"] == "Advance_Watermark":
        advance(db)
    else:
        db.execute(sql(props["script"]))
    return 0


def run(db, run_date, fault="none"):
    run_id = db.execute("SELECT COALESCE(MAX(run_id), 0) + 1 FROM ops.run").fetchone()[0]
    log, status = [], {}
    db.execute("BEGIN")
    for step, activity in enumerate(ACTIVITIES, 1):
        name, attempts, rows, note = activity["name"], 0, 0, ""
        if any(status[d["activity"]] != "Succeeded" for d in activity["dependsOn"]) or "Failed" in status.values():
            state = "Skipped"
        else:
            retries = activity.get("policy", {}).get("retry", 0)
            while True:
                attempts += 1
                try:
                    rows, state, note = execute(db, activity, run_id, run_date, fault), "Succeeded", ""
                    break
                except LoadError as error:
                    state, note = "Failed", str(error)
                    if attempts > retries:
                        break
        status[name] = state
        log.append((run_id, step, name, state, attempts, rows, note))
    failed = [r for r in log if r[3] == "Failed"]
    db.execute("ROLLBACK" if failed else "COMMIT")
    result = "Failed" if failed else "Succeeded"
    db.execute("INSERT INTO ops.run VALUES (?, ?, ?)", [run_id, run_date, result])
    db.executemany("INSERT INTO ops.activity VALUES (?, ?, ?, ?, ?, ?, ?)", log)
    for row in failed:
        db.execute("INSERT INTO ops.alert VALUES (?, ?, ?, ?)", [run_id, row[2], row[6], ALERT_TO])
    return result
