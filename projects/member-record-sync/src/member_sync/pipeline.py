"""Runs the Azure Data Factory pipeline definition: dependsOn order, per-activity retry, restart from the failed activity."""

import json
from pathlib import Path

from . import quality
from .db import COLUMNS, MEMBER

DEFINITION = json.loads((Path(__file__).parent / "pipeline" / "pl_member_sync.json").read_text())
ACTIVITIES = DEFINITION["properties"]["activities"]
STAGED = ["seq", *COLUMNS]
KEPT = [c.split()[0] for c in MEMBER.split(", ")]


class SourceTimeout(Exception):
    pass


def copy_changes(con, system, ctx):
    if system == "bank" and ctx["failures_left"] > 0:
        ctx["failures_left"] -= 1
        raise SourceTimeout("bank source did not answer (simulated timeout)")
    cur = con.execute(
        f"insert or replace into stg_change ({','.join(STAGED)}) select {','.join(STAGED)} from change_log "
        "where system = ? and seq > (select seq from watermark where system = ?)",
        (system, system),
    )
    return cur.rowcount, "rows changed since the last watermark"


def validate(con, ctx):
    held = 0
    for row in con.execute("select * from stg_change order by seq").fetchall():
        previous = con.execute(
            "select balance from source_record where system = ? and source_id = ?", (row["system"], row["source_id"])
        ).fetchone()
        failed = quality.check(row, previous)
        if failed:
            rule, field = failed
            held += con.execute(
                "insert or ignore into quarantine (seq, system, source_id, rule, field, value, owner) values (?,?,?,?,?,?,?)",
                (row["seq"], row["system"], row["source_id"], rule, field, str(row[field]), quality.OWNERS[row["system"]]),
            ).rowcount
    return held, "rows held in quarantine, owner alerted"


def apply_changes(con, ctx):
    clean = "from stg_change where seq not in (select seq from quarantine where open = 1)"
    rows = con.execute(f"select * {clean} order by seq").fetchall()
    for row in rows:
        if row["op"] == "D":
            con.execute("delete from source_record where system = ? and source_id = ?", (row["system"], row["source_id"]))
        else:
            upsert(con, row)
    return len(rows), "inserts, updates and deletes applied"


def upsert(con, row):
    cols = ["system", *KEPT]
    updates = ", ".join(f"{c} = excluded.{c}" for c in KEPT if c != "source_id")
    con.execute(
        f"insert into source_record ({','.join(cols)}) values ({','.join('?' * len(cols))}) "
        f"on conflict (system, source_id) do update set {updates}",
        [row[c] for c in cols],
    )


GOLDEN_SQL = """
with keyed as (
  select *, birth_date || '|' || tax_last4 || '|' || lower(substr(full_name, instr(full_name, ' ') + 1)) as member_key
  from source_record
), ranked as (
  select *,
    first_value(full_name) over (partition by member_key order by system = 'core' desc, changed_on desc) as best_name,
    first_value(email) over (partition by member_key order by email = '', changed_on desc) as best_email,
    first_value(phone) over (partition by member_key order by phone = '', changed_on desc) as best_phone
  from keyed
)
insert into golden
select member_key, max(best_name), max(birth_date), max(tax_last4), max(best_email), max(best_phone),
       sum(balance), group_concat(source_id, ' + '), count(*)
from ranked group by member_key
"""


def build_golden(con, ctx=None):
    con.execute("delete from golden")
    con.execute(GOLDEN_SQL)
    return con.execute("select count(*) from golden").fetchone()[0], "one record per person, newest contact details win"


def advance_watermark(con, ctx):
    con.execute(
        "update watermark set seq = coalesce((select max(seq) from stg_change s where s.system = watermark.system), seq)"
    )
    con.execute("delete from stg_change")
    return 2, "next run starts after these rows"


STEPS = {
    "CopyCoreChanges": lambda con, ctx: copy_changes(con, "core", ctx),
    "CopyBankChanges": lambda con, ctx: copy_changes(con, "bank", ctx),
    "ValidateAndQuarantine": validate,
    "ApplyChanges": apply_changes,
    "BuildGoldenRecords": build_golden,
    "AdvanceWatermark": advance_watermark,
}
FAILURES = {"healthy": 0, "flaky": 2, "down": 99}


def run(con, bank="healthy"):
    last = con.execute("select * from run order by id desc limit 1").fetchone()
    done = {}
    if last and last["status"] == "Failed":
        done = {r["name"]: r for r in con.execute("select * from activity where run_id = ? and status in ('Succeeded','Reused')", (last["id"],))}
    else:
        con.execute("delete from stg_change")
    run_id = con.execute("insert into run (status) values ('InProgress')").lastrowid
    ctx = {"failures_left": FAILURES[bank]}
    status = {}
    for activity in ACTIVITIES:
        name, attempts, rows = activity["name"], 0, 0
        if name in done:
            state, rows, note = "Reused", done[name]["rows"], "succeeded in the failed run, not repeated"
        elif any(status[d["activity"]] not in ("Succeeded", "Reused") for d in activity["dependsOn"]):
            state, note = "Skipped", "an activity it depends on did not succeed"
        else:
            state, note = "Failed", ""
            while state == "Failed" and attempts <= activity["policy"]["retry"]:
                attempts += 1
                con.execute("savepoint step")
                try:
                    rows, note = STEPS[name](con, ctx)
                    state = "Succeeded"
                except SourceTimeout as error:
                    con.execute("rollback to step")
                    note = str(error)
                con.execute("release step")
        status[name] = state
        con.execute("insert into activity values (?,?,?,?,?,?)", (run_id, name, state, attempts, rows, note))
    result = "Failed" if "Failed" in status.values() else "Succeeded"
    con.execute("update run set status = ? where id = ?", (result, run_id))
    con.commit()
    return result


def release(con, quarantine_id, value):
    """Apply a held row with the steward's value. Returns None, or why the value still fails."""
    item = con.execute("select * from quarantine where id = ? and open = 1", (quarantine_id,)).fetchone()
    if not item:
        raise KeyError(quarantine_id)
    row = dict(con.execute("select * from change_log where seq = ?", (item["seq"],)).fetchone())
    field = item["field"]
    try:
        row[field] = float(value) if field == "balance" else value.strip()
    except ValueError:
        return "Balance must be a number"
    # A balance jump is a flag to confirm, so the steward's figure is accepted as checked.
    failed = quality.check(row, None)
    if failed:
        return failed[0]
    newer = con.execute(
        "select 1 from change_log where system = ? and source_id = ? and seq > ? and seq <= (select seq from watermark where system = ?)",
        (row["system"], row["source_id"], row["seq"], row["system"]),
    ).fetchone()
    if not newer:
        upsert(con, row)
    con.execute("update quarantine set open = 0 where id = ?", (quarantine_id,))
    build_golden(con)
    con.commit()
    return None
