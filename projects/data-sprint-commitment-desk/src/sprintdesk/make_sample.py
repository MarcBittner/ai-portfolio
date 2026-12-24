"""Writes the invented team's files into sample/. Run: python -m sprintdesk.make_sample"""
import csv
import io
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

OUT = Path(__file__).with_name("sample")
FIRST = date(2026, 8, 24)
NIGHTS = 42

SOURCES = {  # source table: Airflow task that loads it, usual minutes
    "crm.contacts": ("sync_crm", 18), "ads.spend": ("sync_ad_spend", 12), "web.events": ("load_web_events", 25),
    "gov.school_directory": ("load_school_directory", 9), "app.reviews": ("load_reviews", 14),
}
MODELS = {  # model: parents, usual minutes
    "stg_crm_contacts": (["crm.contacts"], 4), "stg_ad_spend": (["ads.spend"], 3),
    "stg_web_events": (["web.events"], 11), "stg_schools": (["gov.school_directory"], 3),
    "stg_reviews": (["app.reviews"], 6), "dim_school": (["stg_schools"], 5),
    "int_sessions": (["stg_web_events"], 38), "int_lead_matches": (["int_sessions", "stg_crm_contacts"], 14),
    "fct_leads": (["int_lead_matches", "dim_school"], 12), "fct_reviews": (["stg_reviews", "dim_school"], 9),
    "fct_attribution": (["fct_leads", "stg_ad_spend"], 10), "mart_partner_leads": (["fct_leads"], 6),
    "mart_school_profile": (["fct_reviews", "dim_school"], 8), "mart_channel_spend": (["fct_attribution"], 5),
    "export_licensed_schools": (["mart_school_profile"], 7),
}
EXPOSURES = {  # delivery: label, parents, deadline, cost of one late morning
    "partner_lead_delivery": ("Leads sent to partner schools", ["mart_partner_leads"], "05:30", 900),
    "school_profile_pages": ("School profile pages", ["mart_school_profile"], "06:30", 250),
    "licensed_school_file": ("Licensed school file", ["export_licensed_schools"], "07:00", 600),
    "channel_spend_dashboard": ("Channel spend dashboard", ["mart_channel_spend"], "08:00", 60),
}

# Night number: what happened, then who logged how many hours against which table.
SLOW_SESSIONS = {  # int_sessions rescans its whole history; minutes it took
    1: 124, 4: 131, 8: 142, 11: 128, 15: 139, 17: 151, 20: 147, 23: 160, 25: 149, 29: 158, 31: 171, 35: 166, 37: 174, 40: 181,
}
BROKEN = {  # night: task, hour it worked again
    2: ("sync_crm", 7), 12: ("sync_crm", 8), 21: ("sync_crm", 7), 30: ("sync_crm", 9), 39: ("sync_crm", 8),
    9: ("load_school_directory", 8), 33: ("load_school_directory", 9), 27: ("load_reviews", 7),
}
QUOTA = {0, 2, 3, 5, 6, 7, 10, 12, 13, 14, 16, 18, 19, 22, 24, 26, 28, 29, 32, 34, 36, 38, 41}  # heals on retry
ONCALL = [
    (1, "mart_partner_leads", "Imani", 5), (4, "mart_partner_leads", "Imani", 4), (8, "fct_leads", "Imani", 6),
    (11, "mart_partner_leads", "Imani", 5.5), (15, "fct_leads", "Imani", 5.5), (17, "mart_partner_leads", "Imani", 8),
    (20, "int_lead_matches", "Imani", 6.5), (23, "mart_partner_leads", "Imani", 8), (25, "fct_leads", "Teo", 7),
    (29, "mart_partner_leads", "Imani", 7), (31, "fct_leads", "Imani", 9), (35, "mart_partner_leads", "Imani", 8),
    (37, "int_lead_matches", "Imani", 8.5), (40, "mart_partner_leads", "Imani", 9),
    (2, "mart_partner_leads", "Teo", 5), (12, "fct_leads", "Teo", 6), (21, "sync_crm", "Sanjay", 6),
    (30, "mart_partner_leads", "Teo", 7), (39, "stg_crm_contacts", "Teo", 6),
    (9, "mart_school_profile", "Ruth", 3), (33, "export_licensed_schools", "Ruth", 4), (27, "load_reviews", "Sanjay", 3),
    (3, "sync_ad_spend", "Sanjay", 0.5), (13, "sync_ad_spend", "Sanjay", 0.5), (24, "sync_ad_spend", "Sanjay", 0.5),
    (6, "fct_attribution", "Ruth", 2), (19, "looker_extract", "Ruth", 1.5), (34, "fct_attribution", "Ruth", 1),
]
CLOSED = [
    ("dbt", 12, 14), ("dbt", 8, 10), ("dbt", 20, 25), ("dbt", 6, 6), ("dbt", 16, 21), ("dbt", 10, 12.5), ("dbt", 5, 7),
    ("ingestion", 10, 15), ("ingestion", 16, 22), ("ingestion", 8, 12), ("ingestion", 12, 20), ("ingestion", 6, 8),
    ("streaming", 14, 17), ("streaming", 20, 24), ("streaming", 10, 13),
]


def manifest() -> dict:
    ids = {n: f"source.schoolfinder.{n}" for n in SOURCES} | {n: f"model.schoolfinder.{n}" for n in MODELS}
    return {
        "metadata": {"dbt_schema_version": "https://schemas.getdbt.com/dbt/manifest/v12.json",
                     "project_name": "schoolfinder"},
        "nodes": {ids[n]: {"unique_id": ids[n], "name": n, "resource_type": "model", "meta": {},
                           "depends_on": {"nodes": [ids[p] for p in up]}} for n, (up, _) in MODELS.items()},
        "sources": {ids[n]: {"unique_id": ids[n], "name": n.split(".")[1], "resource_type": "source",
                             "meta": {"airflow_task": task}} for n, (task, _) in SOURCES.items()},
        "exposures": {f"exposure.schoolfinder.{n}": {
            "name": n, "label": label, "type": "application", "meta": {"deadline": at, "late_cost": cost},
            "depends_on": {"nodes": [ids[p] for p in up]}} for n, (label, up, at, cost) in EXPOSURES.items()},
    }


def run_history() -> list[list]:
    rng = random.Random(20260824)
    parents = {t: [] for t, _ in SOURCES.values()}
    usual = {t: m for t, m in SOURCES.values()}
    for n, (up, minutes) in MODELS.items():
        parents[n], usual[n] = [SOURCES[p][0] if p in SOURCES else p for p in up], minutes
    rows = []
    for k in range(NIGHTS):
        day = FIRST + timedelta(days=k)
        midnight = datetime.combine(day, datetime.min.time())
        ended = {}
        broken = BROKEN.get(k)
        for task, up in parents.items():
            ready = max([ended[p] for p in up], default=midnight + timedelta(hours=2))
            minutes = SLOW_SESSIONS[k] if task == "int_sessions" and k in SLOW_SESSIONS else usual[task]
            minutes *= rng.uniform(0.92, 1.08)

            def row(n, state, start=None, end=None, retries=2, day=day, task=task):
                stamps = [t.isoformat(timespec="seconds") + "+00:00" if t else "" for t in (start, end)]
                rows.append(["nightly_warehouse", task, day, n, retries, state, *stamps])

            n, retries = 1, 2
            if broken and broken[0] == task:
                for n in (1, 2, 3):
                    row(n, "failed", ready, ready + timedelta(minutes=2))
                    ready += timedelta(minutes=7)
                n, retries = 4, 5
                ready = midnight + timedelta(hours=broken[1], minutes=rng.randint(0, 40))
            elif broken and any(ended[p] > midnight + timedelta(hours=broken[1]) for p in up):
                row(1, "upstream_failed")
                n, retries = 2, 3
            elif task == "sync_ad_spend" and k in QUOTA:
                row(1, "failed", ready, ready + timedelta(minutes=1))
                ready += timedelta(minutes=6)
                n = 2
            ended[task] = ready + timedelta(minutes=minutes)
            row(n, "success", ready, ended[task], retries)
    return rows


def as_csv(head: str, rows) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(head.split(","))
    w.writerows(rows)
    return out.getvalue()


def files() -> dict[str, str]:
    return {
        "manifest.json": json.dumps(manifest(), indent=1) + "\n",
        "task_instances.csv": as_csv("dag_id,task_id,logical_date,try_number,max_tries,state,start_date,end_date",
                                     run_history()),
        "oncall_log.csv": as_csv("run_date,task,engineer,hours",
                                 [(FIRST + timedelta(days=k), t, who, h) for k, t, who, h in sorted(ONCALL)]),
        "closed_tickets.csv": as_csv("ticket,skill,estimate_hours,actual_hours",
                                     [(f"DE-{401 + n}", *c) for n, c in enumerate(CLOSED)]),
    }


if __name__ == "__main__":
    for name, text in files().items():
        (OUT / name).write_text(text)
