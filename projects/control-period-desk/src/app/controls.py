"""Each control is a Python test over the database. A violation has a first failing day and a last one (None: failing today)."""

import hashlib
import json
import sqlite3
from datetime import date, timedelta

from .data import END, START, TODAY

DAY = timedelta(days=1)


def d(s: str) -> date:
    return date.fromisoformat(s)


def violation(key, subject, detail, first: date, last: date | None, rows):
    if (last or TODAY) < START or first > END or (last and last < first):
        return None
    return {"key": key, "subject": subject, "detail": detail, "start": max(first, START).isoformat(),
            "end_day": last.isoformat() if last else None, "rows": rows}


def ref(table, row):
    return {"table": table, **dict(row)}


def over(first_bad: date, stop: str | None):
    """Last failing day for something that was due to stop and did (or did not) on `stop`."""
    if stop is None:
        return (first_bad, None) if first_bad <= TODAY else (first_bad, first_bad - DAY)
    return (first_bad, d(stop))


def leavers(db):
    for s in db.execute("select * from staff where left_on is not null"):
        deadline = d(s["left_on"]) + DAY
        held = [("aws_access", r, r["removed"]) for r in db.execute("select * from aws_access where staff_id=?", (s["id"],))]
        held += [("gcp_access", r, r["revoked"]) for r in db.execute("select * from gcp_access where staff_id=?", (s["id"],))]
        late = [(t, r, stop) for t, r, stop in held if stop is None and deadline < TODAY or stop and d(stop) > deadline]
        if not late:
            continue
        stops = [x[2] for x in late]
        last = None if None in stops else max(d(x) for x in stops)
        lived = ((last or TODAY) - d(s["left_on"])).days
        state = "is still active" if last is None else "was removed"
        yield violation(s["id"], f"{s['name']} (left {s['left_on']})", f"Access {state} {lived} days after the last working day. Allowed: 1.",
                        deadline + DAY, last, [ref("staff", s)] + [ref(t, r) for t, r, _ in late])


def key_age(db):
    for table, who in (("aws_access", "principal"), ("gcp_access", "member")):
        for r in db.execute(f"select * from {table} where key_id is not null"):
            left = r["staff_id"] and db.execute("select left_on from staff where id=?", (r["staff_id"],)).fetchone()[0]
            if left:
                continue
            first_bad = d(r["key_created"]) + 91 * DAY
            stop = r["removed"]
            if (stop and d(stop) < first_bad) or first_bad > TODAY:
                continue
            first, last = over(first_bad, stop)
            yield violation(r["key_id"], f"{r[who]} · {r['key_id']}", "Access key older than 90 days.", first, last, [ref(table, r)])


def mfa(db):
    for r in db.execute("select * from aws_access where console=1"):
        left = db.execute("select left_on from staff where id=?", (r["staff_id"],)).fetchone()[0]
        if r["mfa_on"] and d(r["mfa_on"]) <= START:
            continue
        last = d(r["mfa_on"]) - DAY if r["mfa_on"] else (d(left) if left else None)
        yield violation(f"{r['principal']}@{r['account']}", f"{r['principal']} in AWS {r['account']}", "Console sign-in without a second factor.",
                        START, last, [ref("aws_access", r)])


def privilege(db):
    for table, _, col, admin, since, until in (
        ("aws_access", None, "policy", ("AdministratorAccess",), "key_created", "removed"),
        ("gcp_access", None, "role", ("roles/owner", "roles/editor"), "granted", "revoked"),
    ):
        for r in db.execute(f"select * from {table} where {col} in ({','.join('?' * len(admin))})", admin):
            s = db.execute("select * from staff where id=?", (r["staff_id"],)).fetchone()
            if s is None or s["approved_admin"]:
                continue
            first = d(r[since]) if r[since] else START
            last = d(r[until]) if r[until] else None
            yield violation(f"{table}-{r['id']}", f"{s['name']} · {r[col]}", "Administrator rights for a person who is not on the approved list.",
                            first, last, [ref("staff", s), ref(table, r)])


def review(db):
    for r in db.execute("select * from pull_requests order by id"):
        independent = r["reviewer"] and r["reviewer"] != r["author"]
        if independent and r["reviewed_on"] <= r["merged"]:
            continue
        why = "Merged with no review." if not r["reviewer"] else "The only approval is the author's own." if not independent else "Reviewed only after the merge."
        looked = r["reviewed_on"] if independent else None
        yield violation(f"PR-{r['id']}", f"PR {r['id']} in {r['repo']}", why, d(r["merged"]), d(looked) if looked else None, [ref("pull_requests", r)])


def checks(db):
    for r in db.execute("select * from pull_requests where checks != 'passed'"):
        yield violation(f"PR-{r['id']}", f"PR {r['id']} in {r['repo']}", f"Merged while a security check had not passed ({r['checks']}).",
                        d(r["merged"]), d(r["checks_fixed"]) if r["checks_fixed"] else None, [ref("pull_requests", r)])


def vulns(db):
    limit = {"critical": 7, "high": 30}
    for r in db.execute("select * from findings order by id"):
        if r["severity"] not in limit:
            continue
        first_bad = d(r["found"]) + (limit[r["severity"]] + 1) * DAY
        stop = r["fixed"]
        if (stop and d(stop) < first_bad) or first_bad > TODAY:
            continue
        first, last = over(first_bad, stop)
        yield violation(r["id"], f"{r['id']} · {r['title']}", f"{r['severity'].title()} finding open past {limit[r['severity']]} days.",
                        first, last, [ref("findings", r)])


def logging_on(db):
    for r in db.execute("select * from log_outages"):
        yield violation(f"LOG-{r['id']}", f"{r['cloud']} {r['scope']}", "Audit logging was off.", d(r["off_from"]),
                        d(r["on_again"]) if r["on_again"] else None, [ref("log_outages", r)])


def vendor_reviews(db):
    for r in db.execute("select * from vendors order by id"):
        first_bad = d(r["last_review"]) + 366 * DAY
        new = r["new_review"]
        if (new and d(new) < first_bad) or first_bad > TODAY:
            continue
        yield violation(r["id"], f"{r['name']} ({r['data']})", "No security review within the last 365 days.", first_bad,
                        d(new) if new else None, [ref("vendors", r)])


def policies(db):
    for (name,) in db.execute("select distinct policy from policy_approvals order by policy").fetchall():
        rows = db.execute("select * from policy_approvals where policy=? order by approved_on", (name,)).fetchall()
        for i, r in enumerate(rows):
            first_bad = d(r["approved_on"]) + 366 * DAY
            nxt = rows[i + 1]["approved_on"] if i + 1 < len(rows) else None
            if (nxt and d(nxt) < first_bad) or first_bad > TODAY:
                continue
            yield violation(f"{name}-{r['approved_on']}", f"{name} policy", "Approval older than one year.", first_bad,
                            d(nxt) if nxt else None, [ref("policy_approvals", x) for x in rows])


def acknowledgements(db):
    for s in db.execute("select * from staff where started >= ? order by id", ((START - 14 * DAY).isoformat(),)):
        a = db.execute("select * from acknowledgements where staff_id=?", (s["id"],)).fetchone()
        first_bad = d(s["started"]) + 15 * DAY
        if (a and d(a["acked_on"]) < first_bad) or first_bad > TODAY:
            continue
        yield violation(s["id"], f"{s['name']} (joined {s['started']})", "Security policy not acknowledged within 14 days of joining.",
                        first_bad, d(a["acked_on"]) if a else None, [ref("staff", s)] + ([ref("acknowledgements", a)] if a else []))


def incident(db):
    held = db.execute("select * from exercises where held_on between ? and ?", (START.isoformat(), END.isoformat())).fetchall()
    if not held:
        yield violation("no-exercise", "No exercise", "No incident response exercise in the period.", START, None, [])
    for r in db.execute("select * from exercise_actions order by id"):
        first_bad = d(r["due"]) + DAY
        stop = r["closed"]
        if (stop and d(stop) < first_bad) or first_bad > TODAY:
            continue
        first, last = over(first_bad, stop)
        yield violation(r["id"], f"{r['id']} · {r['action']}", f"Follow-up from the exercise passed its due date ({r['owner']}).",
                        first, last, [ref("exercise_actions", r)])


# id, name, SOC 2 criterion, ISO 27001:2022 Annex A, test, table of the population, filter, rule, business words, fix
CONTROLS = [
    ("IAM-01", "Leavers lose cloud access within a day", "CC6.2, CC6.3", "A.5.18, A.6.5", leavers, "staff", "left_on is not null",
     "Every AWS and GCP login, key and role of a person who left is removed by the next day.", "Someone who has left could still reach company systems.", "Remove the access today"),
    ("IAM-02", "Access keys are replaced within 90 days", "CC6.1", "A.5.17", key_age, "keys", "",
     "No AWS or GCP access key older than 90 days.", "An old key that leaked would keep working.", "Retire the old key today"),
    ("IAM-03", "Every console sign-in has a second factor", "CC6.1", "A.8.5", mfa, "aws_access", "console=1",
     "Every AWS console user has a second factor on every day.", "A stolen password alone would open the cloud console.", "Turn on the second factor today"),
    ("IAM-04", "Administrator rights only for approved people", "CC6.3", "A.8.2", privilege, "admins", "",
     "AdministratorAccess, owner and editor are held only by people on the approved list.", "More people than intended could change or delete production.", "Take the rights away today"),
    ("CHG-01", "Another person approves every merge", "CC8.1", "A.8.32", review, "pull_requests", "1",
     "Each merged pull request was approved, before the merge, by someone other than its author.", "A mistake or unwanted change could reach customers unseen.", "Record a review done today"),
    ("CHG-02", "Security checks pass before a merge", "CC8.1", "A.8.29", checks, "pull_requests", "1",
     "No pull request is merged while a security check has not passed.", "Known weak code could be released.", "Record the check as passing today"),
    ("VUL-01", "Serious findings are fixed in time", "CC7.1", "A.8.8", vulns, "findings", "severity in ('critical','high')",
     "Critical findings are fixed within 7 days, high within 30.", "A known weakness stays open long enough to be used.", "Record the patch as done today"),
    ("LOG-01", "Audit logging stays on", "CC7.2", "A.8.15", logging_on, "scopes", "",
     "AWS and GCP audit logging is on for every account and project, every day.", "For those days we could not show who did what.", "Turn logging back on today"),
    ("VEN-01", "Vendors are reviewed every year", "CC9.2", "A.5.22", vendor_reviews, "vendors", "1",
     "Each vendor holding company data has a security review no older than 365 days.", "A supplier's weakness could become ours without our knowing.", "Record a review done today"),
    ("POL-01", "Policies are approved every year", "CC5.3", "A.5.1", policies, "policy_approvals", "1",
     "Each security policy has an approval no older than 365 days.", "Staff may be working to rules nobody has confirmed still fit.", "Record an approval today"),
    ("POL-02", "New joiners accept the security policy", "CC2.2", "A.6.3", acknowledgements, "joiners", "",
     "Each new joiner acknowledges the security policy within 14 days.", "New people may not know the rules they are held to.", "Record the acknowledgement today"),
    ("IR-01", "Incident exercise and its follow-ups", "CC7.4", "A.5.24", incident, "exercise_actions", "1",
     "An incident exercise is held in the period and its follow-ups are closed by their due dates.", "In a real incident we could repeat a gap we already found.", "Close the follow-up today"),
]
BY_ID = {c[0]: c for c in CONTROLS}


def population(db: sqlite3.Connection, cid: str) -> list[dict]:
    table, where = BY_ID[cid][5], BY_ID[cid][6]
    if table == "keys":
        sql = ["select 'aws' cloud, principal holder, key_id, key_created, removed from aws_access where key_id is not null",
               "select 'gcp' cloud, member holder, key_id, key_created, removed from gcp_access where key_id is not null"]
        return [dict(r) for q in sql for r in db.execute(q)]
    if table == "admins":
        sql = ["select 'aws' cloud, principal holder, policy role from aws_access where policy='AdministratorAccess'",
               "select 'gcp' cloud, member holder, role from gcp_access where role in ('roles/owner','roles/editor')"]
        return [dict(r) for q in sql for r in db.execute(q)]
    if table == "scopes":
        scopes = [("AWS", f"account {a}") for a in ("prod", "staging", "data")] + [("GCP", f"project {p}") for p in ("app-prod", "analytics")]
        return [{"cloud": c, "scope": s, "days_tested": (TODAY - START).days + 1} for c, s in scopes]
    if table == "joiners":
        return [dict(r) for r in db.execute("select id, name, started from staff where started >= ?", ((START - 14 * DAY).isoformat(),))]
    return [dict(r) for r in db.execute(f"select * from {table} where {where}")]


def sample(cid: str, rows: list[dict], size: int = 10) -> list[dict]:
    """The same rows every time: ordered by a hash of control and row."""
    return sorted(rows, key=lambda r: hashlib.sha256((cid + json.dumps(r, sort_keys=True)).encode()).hexdigest())[:size]


def run(db: sqlite3.Connection, cid: str) -> None:
    """Writes what the test finds today. An exception is added or updated, never deleted."""
    n = db.execute("select count(*) from runs where control=?", (cid,)).fetchone()[0] + 1
    found = [v for v in BY_ID[cid][4](db) if v]
    for v in found:
        db.execute(
            "insert into exceptions values(?,?,?,?,?,?,?,?) on conflict(control,key) do update set end_day=excluded.end_day, detail=excluded.detail",
            (cid, v["key"], v["subject"], v["detail"], v["start"], v["end_day"], json.dumps(v["rows"]), n),
        )
    open_now = db.execute("select count(*) from exceptions where control=? and end_day is null", (cid,)).fetchone()[0]
    total = db.execute("select count(*) from exceptions where control=?", (cid,)).fetchone()[0]
    db.execute("insert into runs values(null,?,?,?)", (cid, open_now, total))
    db.commit()


def fix(db: sqlite3.Connection, cid: str, key: str) -> None:
    """Changes the company data as of today. The exception table is not touched: only the next test run reads this."""
    t = TODAY.isoformat()
    rows = json.loads(db.execute("select rows from exceptions where control=? and key=?", (cid, key)).fetchone()[0])
    for r in rows:
        table = r["table"]
        if cid == "IAM-01" and table == "aws_access":
            db.execute("update aws_access set removed=? where id=? and removed is null", (t, r["id"]))
        elif cid == "IAM-01" and table == "gcp_access":
            db.execute("update gcp_access set revoked=? where id=? and revoked is null", (t, r["id"]))
        elif cid == "IAM-02":
            db.execute(f"update {table} set removed=? where id=?", (t, r["id"]))
        elif cid == "IAM-03":
            db.execute("update aws_access set mfa_on=date(?, '+1 day') where id=?", (t, r["id"]))
        elif cid == "IAM-04" and table in ("aws_access", "gcp_access"):
            col = "removed" if table == "aws_access" else "revoked"
            db.execute(f"update {table} set {col}=? where id=?", (t, r["id"]))
        elif cid == "CHG-01":
            db.execute("update pull_requests set reviewer='Security lead', reviewed_on=? where id=?", (t, r["id"]))
        elif cid == "CHG-02":
            db.execute("update pull_requests set checks_fixed=? where id=?", (t, r["id"]))
        elif cid == "VUL-01":
            db.execute("update findings set fixed=? where id=?", (t, r["id"]))
        elif cid == "LOG-01":
            db.execute("update log_outages set on_again=? where id=?", (t, r["id"]))
        elif cid == "VEN-01":
            db.execute("update vendors set new_review=? where id=?", (t, r["id"]))
        elif cid == "POL-02" and table == "staff":
            db.execute("insert into acknowledgements values(null,?,?)", (r["id"], t))
        elif cid == "IR-01":
            db.execute("update exercise_actions set closed=? where id=?", (t, r["id"]))
    if cid == "POL-01":
        db.execute("insert into policy_approvals values(null,?,?,'Head of Engineering')", (rows[-1]["policy"], t))
    db.execute("insert or ignore into fixes values(?,?)", (cid, key))
    db.commit()
