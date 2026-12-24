"""The invented week behind the sample: seven days of queries and a year of reads, the same on every start."""
import csv
import io
import random
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from importlib.resources import files

FIRST = datetime(2026, 11, 30, tzinfo=UTC)
NOW = datetime(2026, 12, 7, 6, 5, tzinfo=UTC)

# connector: (minutes between syncs, minute offset, {table: seconds})
LOADS = {
    "SALESFORCE": (15, 0, {"ACCOUNT": 25, "OPPORTUNITY": 35, "OPPORTUNITY_HISTORY": 80, "EMAIL_MESSAGE": 95}),
    "HUBSPOT": (15, 3, {"CONTACT": 40, "EMAIL_EVENT": 190, "FORM_SUBMISSION": 15}),
    "ZENDESK": (15, 7, {"TICKET": 30, "TICKET_EVENT": 150}),
    "PRODUCT_APP": (15, 9.5, {"SESSION_EVENT": 260, "SUBSCRIPTION": 20}),
    "JIRA": (60, 5, {"ISSUE": 20, "ISSUE_CHANGELOG": 70}),
    "NETSUITE": (360, 20, {"TRANSACTION_LINE": 110, "GL_ACCOUNT": 10}),
}
# The hourly job: (model, seconds after the job starts, seconds it runs).
HOURLY = [("stg_salesforce__account", 0, 20), ("stg_salesforce__opportunity", 0, 25),
          ("stg_salesforce__opportunity_history", 0, 70), ("stg_hubspot__contact", 0, 35),
          ("stg_hubspot__email_event", 20, 280), ("stg_hubspot__form_submission", 25, 15),
          ("stg_zendesk__ticket", 35, 25), ("stg_zendesk__ticket_event", 40, 160),
          ("stg_jira__issue", 60, 15), ("stg_jira__issue_changelog", 70, 90),
          ("stg_product_app__session_event", 75, 330), ("stg_product_app__subscription", 100, 15),
          ("dim_customer", 120, 45), ("fct_ticket_queue", 65, 20), ("fct_lead_score", 165, 50),
          ("fct_pipeline_snapshot", 175, 120), ("fct_ticket_answers", 205, 140), ("fct_delivery_flow", 165, 75),
          ("fct_email_engagement", 305, 330), ("fct_product_usage", 410, 260), ("mart_campaign_attribution", 640, 240),
          ("fct_board_metrics", 400, 420)]
NIGHTLY = [("stg_netsuite__transaction_line", 0, 150), ("stg_netsuite__gl_account", 0, 10),
           ("fct_revenue", 155, 60)]
BAD_NIGHTS = {2, 6, 7}  # Wednesday, Sunday and this morning


def _csv(header: list[str], rows: list) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return out.getvalue()


def queries() -> str:
    rng, rows = random.Random(91), []

    def add(start: datetime, seconds: float, wh: str, user: str, node="", table="", error=""):
        end = start + timedelta(seconds=round(seconds * rng.uniform(0.94, 1.06), 1))
        if end <= NOW:
            rows.append((start.isoformat(timespec="milliseconds"), end.isoformat(timespec="milliseconds"), wh, user,
                         "FAIL" if error else "SUCCESS", node, table, error))

    for schema, (minutes, offset, tables) in LOADS.items():
        t = FIRST + timedelta(minutes=offset)
        while t < NOW:
            at = t
            for table, seconds in tables.items():
                add(at, seconds, "LOAD_WH", "FIVETRAN_USER", table=f"RAW.{schema}.{table}")
                at += timedelta(seconds=seconds)
            t += timedelta(minutes=minutes)

    for hour in range(int((NOW - FIRST).total_seconds() // 3600)):
        start = FIRST + timedelta(hours=hour, minutes=10)
        for model, after, seconds in HOURLY:
            error = ""
            if model == "mart_campaign_attribution" and hour % 4 == 1:
                error, seconds = "Numeric value 'n/a' is not recognized", 15
            if model == "fct_product_usage" and hour in (31, 58, 59, 83, 107, 130, 131, 154, 155):
                error, seconds = "Statement reached its statement or warehouse timeout of 300 second(s)", 300
            add(start + timedelta(seconds=after), seconds, "TRANSFORM_WH", "DBT_PROD", f"model.northlane.{model}",
                error=error)
    for night in range(8):
        start = FIRST + timedelta(days=night, hours=2, minutes=30)
        for model, after, seconds in NIGHTLY:
            bad = night in BAD_NIGHTS
            if bad and model.startswith("fct_"):
                continue  # dbt skips what is built from a failed model
            error = "invalid identifier 'POSTING_PERIOD_ID'" if bad and model.endswith("transaction_line") else ""
            add(start + timedelta(seconds=after), 12 if error else seconds, "TRANSFORM_WH", "DBT_PROD",
                f"model.northlane.{model}", error=error)

    for day in range(8):
        weekday = (FIRST + timedelta(days=day)).weekday() < 5
        for _ in range(110 if weekday else 8):
            at = FIRST + timedelta(days=day, hours=rng.triangular(7, 19, 10))
            add(at, rng.uniform(2, 25), "BI_WH",
                rng.choice(["LOOKER_SVC", "LOOKER_SVC", "SALES_ANALYST", "OPS_ANALYST"]))
    rows.sort()
    return _csv(["START_TIME", "END_TIME", "WAREHOUSE_NAME", "USER_NAME", "EXECUTION_STATUS", "NODE_ID", "LOADED_TABLE",
                 "ERROR_MESSAGE"], rows)


def reads() -> str:
    rng, rows, today = random.Random(19), [], date(2026, 12, 6)
    year = [today - timedelta(days=d) for d in range(364, -1, -1)]
    workdays = [d for d in year if d.weekday() < 5]

    def mart(name: str) -> str:
        return f"ANALYTICS.ANALYTICS_MARTS.{name}"

    for name in ("FCT_REVENUE", "FCT_PIPELINE_SNAPSHOT", "DIM_CUSTOMER", "FCT_TICKET_QUEUE", "FCT_PRODUCT_USAGE"):
        rows += [(d, "LOOKER_SVC", mart(name), rng.randint(4, 40)) for d in workdays]
    rows += [(d, "CRM_SYNC_SVC", mart("FCT_LEAD_SCORE"), 6) for d in year]
    # The support assistant went live in September and reads its answers table every night.
    rows += [(d, "SUPPORT_ASSISTANT_SVC", mart("FCT_TICKET_ANSWERS"), 1) for d in year if d >= date(2026, 9, 14)]
    # Finance opens the board numbers for three days at the start of each quarter.
    rows += [(date(2026, m, d), "FINANCE_ANALYST", mart("FCT_BOARD_METRICS"), 5)
             for m in (1, 4, 7, 10) for d in (6, 7, 8)]
    rows += [(d, "LOOKER_SVC", mart("FCT_DELIVERY_FLOW"), 3) for d in workdays if d < date(2026, 7, 18)]
    rows += [(d, "MARKETING_ANALYST", mart("MART_CAMPAIGN_ATTRIBUTION"), 2) for d in workdays if d < date(2026, 3, 13)]
    rows += [(d, "DBT_PROD", mart("FCT_EMAIL_ENGAGEMENT"), 24) for d in year]
    rows.sort()
    return _csv(["READ_DAY", "USER_NAME", "OBJECT_NAME", "READS"], rows)


@lru_cache(maxsize=1)
def sample_files() -> dict[str, str]:
    here = files("stackdesk") / "sample"
    kept = {n: (here / n).read_text() for n in ("manifest.json", "warehouses.csv", "connector_usage.csv", "team.yaml")}
    return {**kept, "query_history.csv": queries(), "reads.csv": reads()}
