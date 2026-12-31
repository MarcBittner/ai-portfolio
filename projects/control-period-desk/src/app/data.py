"""Made-up company data, written into a fresh SQLite database."""

import sqlite3
from datetime import date, timedelta

START = date(2026, 6, 1)
END = date(2026, 11, 30)
TODAY = END

SCHEMA = """
create table staff(id text primary key, name text, team text, started text, left_on text, approved_admin int);
create table aws_access(id integer primary key, account text, staff_id text, principal text, kind text, policy text,
  key_id text, key_created text, removed text, console int, mfa_on text);
create table gcp_access(id integer primary key, project text, staff_id text, member text, role text,
  key_id text, key_created text, removed text, granted text, revoked text);
create table pull_requests(id integer primary key, repo text, author text, merged text, reviewer text, reviewed_on text,
  checks text, checks_fixed text);
create table findings(id text primary key, title text, asset text, severity text, found text, fixed text);
create table log_outages(id integer primary key, cloud text, scope text, off_from text, on_again text);
create table vendors(id text primary key, name text, data text, last_review text, new_review text);
create table policy_approvals(id integer primary key, policy text, approved_on text, approver text);
create table acknowledgements(id integer primary key, staff_id text, acked_on text);
create table exercises(id text primary key, held_on text, scenario text);
create table exercise_actions(id text primary key, exercise_id text, action text, owner text, due text, closed text);
create table requests(id text primary key, kind text, team text, subject text, opened text, answered text);
create table exceptions(control text, key text, subject text, detail text, start text, end_day text, rows text, first_seen int,
  primary key(control, key));
create table decisions(id integer primary key, control text, key text, kind text, owner text, note text, until text, made_on text);
create table runs(n integer primary key, control text, open_now int, total int);
create table fixes(control text, key text, primary key(control, key));
"""

NAMES = (
    "Avery Blake Casey Devon Ellis Finley Gray Harper Indie Jordan Kai Lane Morgan Noor Oakley Parker Quinn Reese Sage Tatum "
    "Uma Vale Wren Xen Yael Zion Arlo Briar Cleo Dune Ember Flynn Greer Hollis Ines Juno Koa Lark Milo Nico"
).split()
TEAMS = ["Platform", "Product", "Data", "Support", "Sales"]


def day(n: int) -> str:
    return (START + timedelta(days=n)).isoformat()


def build() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)

    def put(table, *v):
        db.execute(f"insert into {table} values({','.join('?' * len(v))})", v)


    staff = {}
    for i, name in enumerate(NAMES):
        sid = f"E{101 + i}"
        team = TEAMS[i % 5]
        staff[sid] = name
        started = date(2024, 1, 8) + timedelta(days=(i * 37) % 700)
        put("staff", sid, name, team, started.isoformat(), None, 1 if team == "Platform" else 0)
    leavers = {"E103": 44, "E112": 79, "E123": 128, "E131": 160}
    for sid, n in leavers.items():
        db.execute("update staff set left_on=? where id=?", (day(n), sid))
    joiners = {"E136": 20, "E137": 55, "E138": 98, "E139": 140}
    for sid, n in joiners.items():
        db.execute("update staff set started=? where id=?", (day(n), sid))

    removed = {"E103": 63, "E112": 79, "E123": 129, "E131": None}
    for i, sid in enumerate(staff):
        team = TEAMS[i % 5]
        if team not in ("Platform", "Product", "Data"):
            continue
        account = ["prod", "staging", "data"][i % 3]
        gone = day(removed[sid]) if sid in removed and removed[sid] is not None else None
        created = day(-60 + (i * 13) % 55)
        replaced = day((-60 + (i * 13) % 55) + 85)
        user = staff[sid].lower()
        policy = "ReadOnlyAccess" if team != "Platform" else "PowerUserAccess"
        mfa = day(-200)
        console_from = -60 + (i * 13) % 55
        if sid in leavers:
            put("aws_access", None, account, sid, user, "person", policy, f"AKIA-EXAMPLE-{sid}", day(30), gone, 1, mfa)
        else:
            old = sid in ("E107", "E117")
            put("aws_access", None, account, sid, user, "person", policy, f"AKIA-EXAMPLE-{sid}-1", created, None if old else replaced, 0, None)
            if not old:
                for gen, offset in ((2, 85), (3, 170)):
                    begin = console_from + offset
                    end = day(begin + 85) if gen == 2 else None
                    put("aws_access", None, account, sid, user, "person", policy, f"AKIA-EXAMPLE-{sid}-{gen}", day(begin), end, 0, None)
            put("aws_access", None, account, sid, user, "person", policy, None, None, None, 1, mfa)
    put("aws_access", None, "prod", "E102", "blake", "person", "AdministratorAccess", None, None, None, 0, None)
    admin_id = db.execute("insert into aws_access values(null,'prod','E132','flynn','person','AdministratorAccess',null,?,?,0,null)", (day(101), None))
    assert admin_id.lastrowid

    for i, sid in enumerate(s for j, s in enumerate(staff) if TEAMS[j % 5] in ("Platform", "Data")):
        project = ["app-prod", "analytics"][i % 2]
        gone = day(removed[sid]) if sid in removed and removed[sid] is not None else None
        role = "roles/viewer" if i % 3 else "roles/editor"
        if role == "roles/editor" and not db.execute("select approved_admin from staff where id=?", (sid,)).fetchone()[0]:
            role = "roles/viewer"
        put("gcp_access", None, project, sid, f"{staff[sid].lower()}@sample.example", role, None, None, None, day(-90), gone)
    put("gcp_access", None, "app-prod", "E133", "greer@sample.example", "roles/owner", None, None, None, day(112), day(139))
    for n, (project, key, created, gone) in enumerate([
        ("app-prod", "ci-deploy", -30, 55), ("app-prod", "ci-deploy", 55, 140), ("app-prod", "ci-deploy", 140, None),
        ("analytics", "etl-loader", -48, None),
    ]):
        put("gcp_access", None, project, None, f"{key}@{project}.iam.example", "roles/storage.objectAdmin", f"sa-key-{n + 1}", day(created),
            None if gone is None else day(gone), day(created), None)

    engineers = [s for j, s in enumerate(staff) if TEAMS[j % 5] in ("Platform", "Product") and s not in leavers and s not in joiners]
    repos = ["edge-api", "billing", "mobile", "infra"]
    for n in range(240):
        author = engineers[n % len(engineers)]
        reviewer = engineers[(n + 3) % len(engineers)]
        merged = (n * 182) // 240
        rev, rev_on, checks, fixed = reviewer, day(merged), "passed", None
        if n == 41:
            rev, rev_on = None, None
        if n == 133:
            rev = author
        if n == 201:
            rev, rev_on = None, None
        put("pull_requests", 1000 + n, repos[n % 4], author, day(merged), rev, rev_on, checks, fixed)

    for n in range(36):
        sev = ["critical", "high", "high", "medium"][n % 4]
        found = (n * 5) % 170
        fixed = found + {"critical": 4, "high": 19, "medium": 40}[sev]
        put("findings", f"F-{n + 1:02d}", ["Outdated library", "Public storage rule", "Unpatched base image", "Weak TLS setting"][n % 4],
            ["edge-api", "billing", "mobile", "infra"][(n // 2) % 4], sev, day(found), day(fixed) if fixed <= 182 else None)
    for fid, title, asset, sev, found, fixed in [
        ("F-41", "Remote code flaw in a parsing library", "edge-api", "critical", 66, 82),
        ("F-42", "Database reachable from a wider network than needed", "billing", "high", 100, 151),
        ("F-43", "Container base image behind on security patches", "mobile", "high", 131, None),
    ]:
        put("findings", fid, title, asset, sev, day(found), None if fixed is None else day(fixed))

    put("log_outages", None, "AWS", "account staging", day(73), day(76))
    put("log_outages", None, "GCP", "project analytics", day(118), day(118))

    for vid, name, data, last in [
        ("V-01", "Payroll service", "staff data", -100), ("V-02", "Cloud host", "customer data", -40), ("V-03", "Help desk tool", "customer data", -290),
        ("V-04", "Email sender", "customer email", -360), ("V-05", "Error tracker", "request logs", -210), ("V-06", "Code host", "source code", -20),
        ("V-07", "Analytics tool", "usage data", -330),
    ]:
        new = None
        if vid == "V-07":
            new = day(52)
        if vid == "V-03":
            new = day(70)
        put("vendors", vid, name, data, day(last), new)

    for policy, first, renewed in [
        ("Access control", -120, None), ("Change management", -150, None), ("Incident response", -250, None), ("Vendor management", -300, 75),
        ("Business continuity", -340, 58), ("Risk management", -365 - 45, None), ("Acceptable use", -80, None),
    ]:
        put("policy_approvals", None, policy, day(first), "Head of Engineering")
        if renewed is not None:
            put("policy_approvals", None, policy, day(renewed), "Head of Engineering")

    for sid, after in [("E136", 6), ("E137", 11), ("E138", 9), ("E139", 12)]:
        put("acknowledgements", None, sid, day(joiners[sid] + after))

    put("exercises", "EX-1", day(84), "Tabletop: a leaked cloud access key")
    for aid, action, owner, due, closed in [
        ("A-1", "Write the key revocation runbook", "Platform lead", 98, 95),
        ("A-2", "Name a backup incident commander", "Security lead", 98, 97),
        ("A-3", "Alert on use of a key from a new network", "Platform lead", 114, None),
        ("A-4", "Draft the customer notice template", "Support lead", 114, 130),
    ]:
        put("exercise_actions", aid, "EX-1", action, owner, day(due), None if closed is None else day(closed))

    for n in range(90):
        kind = "security review" if n % 3 else "exception request"
        opened = (n * 181) // 90
        wait = 1 + (n * 7) % 4 + (6 if 75 <= opened <= 125 and n % 2 else 0) + (5 if n % 23 == 0 else 0)
        answered = day(opened + wait) if opened + wait <= 182 and n < 86 else None
        put("requests", f"R-{n + 1:03d}", kind, TEAMS[n % 3], ["New data flow", "New vendor", "Firewall rule", "Temporary admin access"][n % 4],
            day(opened), answered)
    db.commit()
    return db
