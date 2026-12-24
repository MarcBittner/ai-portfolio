"""A stack small enough to work out by hand. As of Monday 2026-12-07 06:00 UTC."""
import json
from datetime import UTC, date, datetime, timedelta

import yaml

MONDAY = datetime(2026, 12, 7, 6, tzinfo=UTC)
TEAM = {
    "prices": {"credit": 3.0, "engineer_hour": 1.0,
               "connector_rows": [{"up_to_million": 1, "per_million": 500}, {"per_million": 100}]},
    "people": [{"name": "Ada", "hours": 40, "knows": ["crm", "dbt", "snowflake"]}],
    "hours": {"stop": 3, "slow-load": 2, "slow-build": 4, "setting": 1, "fix": 8},
    "pipeline_users": ["DBT", "LOADER"], "unwritten_promise_hours": 24, "hours_per_failure": 1,
}


def model(name, *parents):
    ids = [p if "." in p else f"model.p.{p}" for p in parents]
    return {"unique_id": f"model.p.{name}", "resource_type": "model", "name": name, "database": "dw", "schema": "m",
            "alias": name, "fqn": ["p", name], "depends_on": {"nodes": ids}, "config": {"materialized": "table"}}


def source(table, schema="crm"):
    return {"unique_id": f"source.p.{schema}.{table}", "resource_type": "source", "name": table, "database": "raw",
            "schema": schema, "identifier": table, "fqn": ["p", schema, table]}


def exposure(name, *parents, hours=24):
    return {"unique_id": f"exposure.p.{name}", "name": name, "type": "dashboard", "owner": {"name": f"{name} owner"},
            "depends_on": {"nodes": [f"model.p.{p}" for p in parents]}, "meta": {"fresh_within_hours": hours}}


def stack(models=(), sources=(), exposures=(), queries=(), reads=(), usage=(), warehouses=(("WH", "X-Small", 60),),
          team=None):
    """queries: (node or schema.table, warehouse, start, seconds, status). reads: (day, user, object)."""
    def keyed(xs):
        return {x["unique_id"]: x for x in xs}

    q = ["START_TIME,END_TIME,WAREHOUSE_NAME,USER_NAME,EXECUTION_STATUS,NODE_ID,LOADED_TABLE,ERROR_MESSAGE"]
    for what, wh, start, secs, status in queries:
        user, node, table = ("DBT", f"model.p.{what}", "") if "." not in what else ("LOADER", "", f"RAW.{what}")
        end = start + timedelta(seconds=secs)
        q.append(f"{start.isoformat()},{end.isoformat()},{wh},{user},{status},{node},{table},")
    r = ["READ_DAY,USER_NAME,OBJECT_NAME,READS"] + [f"{d},{u},{o},1" for d, u, o in reads]
    c = ["CONNECTOR,SCHEMA_NAME,TABLE_NAME,SYNC_MINUTES,PAID_ROWS"] + [",".join(map(str, u)) for u in usage]
    w = ["NAME,SIZE,AUTO_SUSPEND"] + [",".join(map(str, x)) for x in warehouses]
    return {"manifest.json": json.dumps({"nodes": keyed(models), "sources": keyed(sources),
                                         "exposures": keyed(exposures)}),
            "query_history.csv": "\n".join(q), "reads.csv": "\n".join(r), "connector_usage.csv": "\n".join(c),
            "warehouses.csv": "\n".join(w), "team.yaml": yaml.safe_dump({**TEAM, **(team or {})})}


def daily(user, obj, days=100, last=date(2026, 12, 6)):
    return [(last - timedelta(d), user, obj) for d in range(days)]


def every(what, wh, hours, secs, days=7, offset=0, status="SUCCESS"):
    first = MONDAY - timedelta(days=days)
    return [(what, wh, first + timedelta(hours=h, seconds=offset), secs, status)
            for h in (i * hours for i in range(int(days * 24 / hours)))]
