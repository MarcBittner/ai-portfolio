"""Order scanner findings: severity first, then internet exposure, then age."""

import csv
import io

COLUMNS = ["id", "severity", "resource", "title", "internet_facing", "fix_available", "days_open"]
RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}
DUE_DAYS = {"critical": 15, "high": 30, "medium": 90, "low": 180}

SAMPLE = """id,severity,resource,title,internet_facing,fix_available,days_open
F-01,high,gitlab-runner-2,Outdated runner package,no,yes,41
F-02,critical,harbor-node-1,Remote code flaw in image library,no,yes,3
F-03,medium,bastion-a,Weak SSH ciphers,yes,yes,120
F-04,critical,keycloak-lb,Library flaw on the sign-in front end,yes,yes,9
F-05,low,build-cache,Banner shows version,no,no,12
F-06,high,pulp-worker,Kernel flaw with no patch yet,no,no,8
"""


def order(text):
    reader = csv.DictReader(io.StringIO(text.strip()))
    if reader.fieldnames != COLUMNS:
        raise ValueError("csv: the first line must be " + ",".join(COLUMNS))
    rows = []
    for number, row in enumerate(reader, start=2):
        severity = (row["severity"] or "").strip().lower()
        days = (row["days_open"] or "").strip()
        if severity not in RANK:
            raise ValueError(f"csv line {number}, severity: use critical, high, medium or low")
        if not days.isascii() or not days.isdigit() or len(days) > 5:
            raise ValueError(f"csv line {number}, days_open: use a whole number of days")
        exposed = (row["internet_facing"] or "").strip().lower() == "yes"
        patch = (row["fix_available"] or "").strip().lower() == "yes"
        left = DUE_DAYS[severity] - int(days)
        rows.append({"id": row["id"], "severity": severity, "resource": row["resource"], "title": row["title"], "internet_facing": exposed,
                     "days_left": left, "next": "Patch in an approved window" if patch else "No patch: record a mitigation and ask for a risk acceptance"})
    rows.sort(key=lambda r: (RANK[r["severity"]], not r["internet_facing"], r["days_left"]))
    return {"rows": rows, "overdue": sum(r["days_left"] < 0 for r in rows), "due_days": DUE_DAYS}
