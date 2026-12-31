"""A made-up lender's database copy: checks, a real copy between two SQLite databases, fixes, checks again."""
import re
import sqlite3

# version: SQL Server major version. A backup never restores onto an older one.
ENVS = {
    "Production": {"server": "sql-prod-02", "version": 15, "free_gb": 410, "sessions": 41, "db": "Harbor_Prod"},
    "UAT": {"server": "sql-uat-01", "version": 15, "free_gb": 130, "sessions": 3, "db": "Harbor_UAT"},
    "Test": {"server": "sql-test-01", "version": 14, "free_gb": 60, "sessions": 0, "db": "Harbor_Test"},
}
SIZE_GB = 84
TICKET = {"number": "CHG0042117", "source": "Production", "target": "UAT", "start": "19:00", "end": "21:00"}
NAMES = ["Avery Quill", "Bo Larkin", "Cass Merriweather", "Dee Okonkwo", "Eli Stroud", "Fern Vasquez",
         "Gil Hartnett", "Hana Ibsen", "Ira Molloy", "Juno Pell", "Kit Ramsdale", "Lou Sato"]
PREPARE = {"sessions": "Close the open sessions", "backup": "Back up the target first"}
MOVE = {"Production": "prod", "UAT": "uat", "Test": "test"}


def minutes(text):
    m = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)", text)
    if not m:
        raise ValueError("Write the time as 19:10")
    return int(m[1]) * 60 + int(m[2])


def precheck(source, target, now, done):
    if source not in ENVS or target not in ENVS:
        raise ValueError("Pick Production, UAT or Test")
    s, t = ENVS[source], ENVS[target]
    when = minutes(now)
    found = []

    def add(key, ok, title, text, owner="You", fix=None):
        found.append({"id": key, "ok": ok, "title": title, "text": text, "owner": owner, "fix": fix})

    safe = target != "Production" and source != target
    add("direction", safe, "Direction of the copy",
        f"{source} into {target}." if safe else
        ("A copy never goes into Production." if target == "Production" else "Source and target are the same."))
    match = (source, target) == (TICKET["source"], TICKET["target"])
    add("ticket", match, "The change ticket",
        f"{TICKET['number']} is approved for {TICKET['source']} into {TICKET['target']}"
        + ("." if match else f", not {source} into {target}."))
    inside = minutes(TICKET["start"]) <= when <= minutes(TICKET["end"])
    add("window", inside, "Change window",
        f"{now} is {'inside' if inside else 'outside'} {TICKET['start']} to {TICKET['end']}.")
    add("version", s["version"] <= t["version"], "SQL Server version",
        f"Source runs major version {s['version']}, target {t['version']}."
        + ("" if s["version"] <= t["version"] else " A backup cannot be restored onto an older version."), "DBA")
    need = SIZE_GB
    add("space", t["free_gb"] >= need, "Disk space on the target",
        f"{need} GB needed, {t['free_gb']} GB free on {t['server']}.", "DBA")
    if safe:
        closed = "sessions" in done or not t["sessions"]
        add("sessions", closed, "Open sessions on the target",
            "None." if closed else f"{t['sessions']} sessions are open on {t['db']}. The restore would fail.",
            "DBA", None if closed else "sessions")
        add("backup", "backup" in done, "Backup of the target",
            "Taken tonight." if "backup" in done else
            f"{t['db']} has no backup from tonight. The restore overwrites it for good.", "DBA",
            None if "backup" in done else "backup")
    return found


def settings_of(env):
    p = MOVE[env]
    return {"NotifyQueue": f"amqp://rabbit-{p}-01/loan-events", "SmtpHost": f"smtp-relay.{p}.harbor.invalid",
            "DocumentShare": rf"\\files-{p}-01\loandocs",
            "CreditBureauUrl": f"https://bureau.invalid/{'live' if env == 'Production' else 'sandbox'}"}


def build_source(env):
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE borrower(id INTEGER PRIMARY KEY, name TEXT, email TEXT, ssn TEXT);
        CREATE TABLE loan(id INTEGER PRIMARY KEY, borrower_id INTEGER, amount INTEGER, status TEXT);
        CREATE TABLE app_setting(name TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE agent_job(name TEXT PRIMARY KEY, enabled INTEGER);
        CREATE TABLE db_user(name TEXT PRIMARY KEY, login_mapped INTEGER);
        CREATE TABLE outbox(id INTEGER PRIMARY KEY, borrower_id INTEGER, kind TEXT, sent INTEGER);
    """)
    for i, name in enumerate(NAMES, 1):
        first, last = name.lower().split()
        db.execute("INSERT INTO borrower VALUES(?,?,?,?)",
                   (i, name, f"{first}.{last}@mail.invalid", f"9{i:02d}-{40 + i}-{1000 + i * 37}"))
        db.execute("INSERT INTO loan VALUES(?,?,?,?)", (i, i, 180000 + i * 12500, "closing" if i % 3 else "funded"))
        db.execute("INSERT INTO outbox VALUES(?,?,?,?)", (i, i, "Payment reminder", 0))
    db.executemany("INSERT INTO app_setting VALUES(?,?)", settings_of(env).items())
    db.executemany("INSERT INTO agent_job VALUES(?,1)", [("Send payment reminders",), ("Nightly wire export",)])
    db.executemany("INSERT INTO db_user VALUES(?,1)", [("svc_los_app",), ("svc_reporting",)])
    db.commit()  # backup() never returns while the source holds an open write
    return db


def restore(source, target):
    """The copy itself. Database users arrive without a login on the target server."""
    src, dst = build_source(source), sqlite3.connect(":memory:")
    src.backup(dst)
    dst.execute("UPDATE db_user SET login_mapped=0")
    return src, dst


def fixes(target):
    keep = settings_of(target)
    return {
        "jobs": {"title": "Disable the copied jobs", "team": "DBA",
                 "run": ["UPDATE agent_job SET enabled=0"],
                 "tsql": "\n".join(f"EXEC msdb.dbo.sp_update_job @job_name = N'{n}', @enabled = 0;"
                                   for n in ("Send payment reminders", "Nightly wire export"))},
        "outbox": {"title": "Clear the unsent messages", "team": "Dev Support",
                   "run": ["DELETE FROM outbox WHERE sent=0"],
                   "tsql": "DELETE FROM dbo.outbox WHERE sent = 0;"},
        "settings": {"title": f"Point the settings at {target}", "team": "Dev Support",
                     "run": [("UPDATE app_setting SET value=? WHERE name=?", (v, k)) for k, v in keep.items()],
                     "tsql": "\n".join(f"UPDATE dbo.app_setting SET value = N'{v}' WHERE name = N'{k}';"
                                       for k, v in keep.items())},
        "mask": {"title": "Mask borrower data", "team": "DBA",
                 "run": [("UPDATE borrower SET name='Borrower '||id, email='borrower'||id||'@example.invalid', "
                          "ssn='000-00-'||printf('%04d',id)")],
                 "tsql": "UPDATE dbo.borrower\nSET name = CONCAT('Borrower ', id),\n"
                         "    email = CONCAT('borrower', id, '@example.invalid'),\n"
                         "    ssn = CONCAT('000-00-', RIGHT(CONCAT('0000', id), 4));"},
        "users": {"title": "Map the database users to logins", "team": "DBA",
                  "run": ["UPDATE db_user SET login_mapped=1"],
                  "tsql": "ALTER USER [svc_los_app] WITH LOGIN = [svc_los_app];\n"
                          "ALTER USER [svc_reporting] WITH LOGIN = [svc_reporting];"},
    }


def one(db, sql, *args):
    return db.execute(sql, args).fetchone()[0]


def postcheck(src, dst, source, target):
    prod = MOVE["Production"]
    counts = [one(src, f"SELECT COUNT(*) FROM {t}") == one(dst, f"SELECT COUNT(*) FROM {t}")
              for t in ("borrower", "loan")]
    rows = [
        ("rows", "Borrowers and loans all arrived", "DBA", None,
         "SELECT COUNT(*) FROM borrower;  SELECT COUNT(*) FROM loan;", 0 if all(counts) else 1,
         "Row counts match the source.", "Row counts differ from the source."),
        ("users", "Database users have logins", "DBA", "users",
         "SELECT COUNT(*) FROM db_user WHERE login_mapped = 0;", None,
         "Every user has a login.", "{n} users have no login, so the application cannot sign in."),
        ("settings", f"No setting points at {source}", "Dev Support", "settings",
         f"SELECT COUNT(*) FROM app_setting WHERE value LIKE '%{prod}%' OR value LIKE '%/live';", None,
         f"All settings point at {target}.", "{n} settings still point at Production."),
        ("jobs", "Copied jobs are off", "DBA", "jobs",
         "SELECT COUNT(*) FROM agent_job WHERE enabled = 1;", None,
         "No copied job will run.", "{n} jobs would run on their schedule."),
        ("outbox", "No unsent message came along", "Dev Support", "outbox",
         "SELECT COUNT(*) FROM outbox WHERE sent = 0;", None,
         "Nothing is waiting to be sent.", "{n} payment reminders are waiting to be sent."),
        ("mask", "Borrower data is masked", "DBA", "mask",
         "SELECT COUNT(*) FROM borrower WHERE ssn NOT LIKE '000-00-%' OR email NOT LIKE '%@example.invalid';", None,
         "No real-looking number or address is left.", "{n} borrowers keep their name, email and tax number."),
    ]
    out = []
    for key, title, team, fix, query, n, good, bad in rows:
        n = one(dst, query.rstrip(";")) if n is None else n
        out.append({"id": key, "title": title, "team": team, "fix": fix, "query": query, "count": n,
                    "ok": n == 0, "text": good if n == 0 else bad.format(n=n)})
    return out


def what_start_does(dst):
    """What the application would do if it were started on the copy as it stands."""
    waiting = one(dst, "SELECT COUNT(*) FROM outbox WHERE sent=0")
    live_mail = "prod" in one(dst, "SELECT value FROM app_setting WHERE name='SmtpHost'")
    masked = one(dst, "SELECT COUNT(*) FROM borrower WHERE email NOT LIKE '%@example.invalid'") == 0
    unmapped = one(dst, "SELECT COUNT(*) FROM db_user WHERE login_mapped=0")
    if unmapped:
        return {"level": "stops", "text": "The application does not start: its database user has no login."}
    if waiting and live_mail and not masked:
        return {"level": "harm", "text": f"{waiting} payment reminders would go to the borrowers' own addresses "
                                          "through the Production mail relay."}
    if live_mail or "prod" in one(dst, "SELECT value FROM app_setting WHERE name='NotifyQueue'"):
        return {"level": "harm", "text": "This copy would send loan events or mail through Production."}
    if waiting and not masked:
        return {"level": "harm", "text": f"{waiting} reminders with real borrower addresses would be sent from here."}
    return {"level": "ok", "text": "The application starts and touches nothing outside this environment."}


def powershell(target, checks):
    t = ENVS[target]
    body = "\n".join(f"  '{c['id']}' = \"{c['query'].split(';')[0]}\"" for c in checks if c["id"] != "rows")
    return ("# Post-copy check. Read only. Needs the SqlServer module and Windows sign-in.\n"
            f"$server = '{t['server']}'; $database = '{t['db']}'\n$checks = [ordered]@{{\n{body}\n}}\n"
            "$failed = 0\nforeach ($name in $checks.Keys) {\n"
            "  $n = (Invoke-Sqlcmd -ServerInstance $server -Database $database -Query $checks[$name] "
            "-ErrorAction Stop)[0]\n"
            "  if ($n -ne 0) { $failed++ }\n"
            "  '{0,-9} {1}' -f $name, $(if ($n -eq 0) { 'PASS' } else { \"FAIL ($n)\" })\n"
            "}\nif ($failed) { exit 1 }\n")


def backup_script(source, target):
    s, t = ENVS[source], ENVS[target]
    disk = f"N'\\\\backups\\copy\\{TICKET['number']}.bak'"
    return (f"-- on {s['server']}\nBACKUP DATABASE [{s['db']}]\n  TO DISK = {disk}\n"
            "  WITH COPY_ONLY, CHECKSUM, COMPRESSION;\n\n"
            f"-- on {t['server']}\nRESTORE VERIFYONLY FROM DISK = {disk} "
            "WITH CHECKSUM;\n"
            f"ALTER DATABASE [{t['db']}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE;\n"
            f"RESTORE DATABASE [{t['db']}]\n  FROM DISK = {disk}\n"
            f"  WITH REPLACE, CHECKSUM,\n  MOVE N'Harbor' TO N'D:\\Data\\{t['db']}.mdf',\n"
            f"  MOVE N'Harbor_log' TO N'L:\\Log\\{t['db']}.ldf';\n"
            f"ALTER DATABASE [{t['db']}] SET MULTI_USER;\n")


def ticket_note(state):
    lines = [f"{TICKET['number']}: copy {state['source']} to {state['target']}, {state['now']}."]
    lines += [f"Before: {c['title']}: {'pass' if c['ok'] else 'BLOCKED'}. {c['text']}" for c in state["before"]]
    if state["copied"]:
        lines.append("Done: " + (", ".join(state["applied"]) or "copy only") + ".")
        lines += [f"After: {c['title']}: {'pass' if c['ok'] else 'FAIL'}. {c['text']}" for c in state["after"]]
        lines.append("Result: ready for customer handoff." if state["ready"] else "Result: NOT ready for handoff.")
        open_ = [f"{c['title']} -> {c['team']}" for c in state["after"] if not c["ok"]]
        if open_:
            lines.append("Open, with the team to ask: " + "; ".join(open_) + ".")
    else:
        lines.append("Result: not started.")
    return "\n".join(lines)


def run(source, target, now, prepared, copied, applied):
    unknown = [p for p in prepared if p not in PREPARE] + [a for a in applied if a not in fixes("UAT")]
    if unknown:
        raise ValueError(f"Unknown step: {unknown[0][:30]}")
    before = precheck(source, target, now, set(prepared))
    blocked = [c for c in before if not c["ok"]]
    state = {"source": source, "target": target, "now": now, "before": before, "blocked": len(blocked),
             "copied": False, "after": [], "applied": [], "ready": False, "start": None, "fixes": [],
             "scripts": {}}
    if copied and not blocked:
        src, dst = restore(source, target)
        menu = fixes(target)
        for key in dict.fromkeys(applied):
            for stmt in menu[key]["run"]:
                dst.execute(*(stmt if isinstance(stmt, tuple) else (stmt,)))
            state["applied"].append(menu[key]["title"])
        after = postcheck(src, dst, source, target)
        state.update(copied=True, after=after, ready=all(c["ok"] for c in after), start=what_start_does(dst),
                     fixes=[{"id": k, "title": f["title"], "tsql": f["tsql"], "done": k in applied}
                            for k, f in menu.items()],
                     sample=[dict(zip(("name", "email", "ssn"), r)) for r in
                             dst.execute("SELECT name,email,ssn FROM borrower ORDER BY id LIMIT 3")])
        state["scripts"]["PowerShell check"] = powershell(target, after)
        src.close()
        dst.close()
    if not blocked:
        state["scripts"] = {"Backup and restore (T-SQL)": backup_script(source, target), **state["scripts"]}
    state["note"] = ticket_note(state)
    return state
