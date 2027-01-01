"""Small worlds for the tests: every feed fresh unless the test says otherwise."""

import csv
import io

from doubtdesk.sample import COLUMNS, RULES

NOW = "2027-01-12T08:00"


def table(name, *rows):
    out = io.StringIO()
    w = csv.DictWriter(out, COLUMNS[name], restval="", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def desk(late=(), rules=None, **rows):
    tables = {n: table(n, *rows.get(n, [])) for n in COLUMNS}
    feeds = {n: {"synced": "2027-01-10T08:00" if n in late else NOW, "limit_hours": 24, "pending": ""}
             for n in COLUMNS if n != "messages"}
    return {"now": NOW, "tables": tables, "feeds": feeds, "rules": {**RULES, **(rules or {})},
            "answers": [], "switches": {}, "sent": []}


def person(company="Alder Foods", domain="alder.example", **more):
    return {"email": f"ana@{domain}", "name": "Ana Wu", "company": company, "status": "ok",
            "last_email": "2026-12-01", **more}


def message(play="intro", company="Alder Foods", domain="alder.example", **more):
    return {"id": "M-1", "agent": "Web agent", "play": play, "company": company, "domain": domain,
            "email": f"ana@{domain}", "because": "Read a guide", **more}


def plan(company="Alder Foods", domain="alder.example", **more):
    return {"id": "B-1", "name": company, "domain": domain, "status": "active", "plan_tb": 50,
            "renews": "2027-08-01", "overdue_days": 0, **more}


def usage(used, company="Alder Foods", domain="alder.example", **more):
    return {"id": "W-1", "name": company, "domain": domain, "used_tb": used, **more}


def ticket(severity="P1", status="open", company="Alder Foods", domain="alder.example", **more):
    return {"id": "T-1", "name": company, "domain": domain, "severity": severity, "status": status,
            "opened": "2027-01-11", **more}
