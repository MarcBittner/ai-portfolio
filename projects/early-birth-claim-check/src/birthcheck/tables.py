"""Runs the three dbt models on DuckDB and joins them into one table of pregnancies."""

import json
import os
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from birthcheck import generator

DBT_DIR = Path(__file__).parent / "dbt"
DEFINITIONS = ("signup", "first_talk", "third_talk")


def load(raw: dict, path: Path) -> None:
    path.unlink(missing_ok=True)
    with duckdb.connect(str(path)) as con:
        for name, table in raw.items():
            con.register("incoming", table)
            dates = [c for c in table.columns if c.endswith("_date") or c.endswith("_on")]
            replace = ", ".join(f"{c}::date as {c}" for c in dates)
            select = f"* replace ({replace})" if dates else "*"
            con.execute(f"create table raw_{name} as select {select} from incoming")
            con.unregister("incoming")


def dbt(path: Path, work: Path, *args: str) -> None:
    from dbt.cli.main import dbtRunner

    os.environ["BIRTHCHECK_DB"] = str(path)
    os.environ["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"
    result = dbtRunner().invoke(
        [*args, "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR), "--target-path",
         str(work / "target"), "--log-path", str(work / "logs"), "--quiet"]
    )
    if not result.success:
        raise RuntimeError(f"dbt {' '.join(args)} failed: {result.exception or result.result}")


def unit_tests(work: Path) -> None:
    raw, _ = generator.make(plans=(generator.Plan("A", 60, 0.0, -3.7, -3.9, 0.0),), seed=1)
    load(raw, work / "unit.duckdb")
    dbt(work / "unit.duckdb", work, "run")
    dbt(work / "unit.duckdb", work, "test", "--select", "test_type:unit")


def run(raw: dict, work: Path, definitions=DEFINITIONS) -> dict:
    """The table of pregnancies for each definition of a member, as dbt makes it."""
    db = work / "plans.duckdb"
    load(raw, db)
    out = {}
    for number, how in enumerate(definitions):
        select = [] if number == 0 else ["--select", "members"]
        dbt(db, work, "run", "--vars", json.dumps({"member_from": how}), *select)
        with duckdb.connect(str(db)) as con:
            table = con.execute(
                "select p.*, m.member_day, c.cost, c.bills_complete from pregnancies p "
                "left join members m using (plan, person_id, preg_no) "
                "left join birth_costs c using (plan, person_id, preg_no) order by plan, person_id, preg_no"
            ).df()
        out[how] = with_features(table, raw)
    return out


def with_features(table: pd.DataFrame, raw: dict) -> pd.DataFrame:
    """Adds what the history file says about each mother. Event days count from the pregnancy's start."""
    f = table.copy()
    for column in ("member_day", "cost", "end_day", "end_week"):
        f[column] = f[column].astype("float64")
    f["bills_complete"] = f["bills_complete"].astype("boolean").fillna(False).astype(bool)
    f["start_date"] = pd.to_datetime(f["start_date"])
    f["end_date"] = pd.to_datetime(f["end_date"])
    who = raw["mothers"].drop_duplicates(["plan", "person_id"])
    f = f.merge(who, on=["plan", "person_id"], how="left", validate="many_to_one")
    f["age"] = ((f["start_date"] - pd.to_datetime(f["birth_date"])).dt.days // 365.25).astype(int)
    f["distance"] = f["distance_km"]

    keys = f[["plan", "person_id", "preg_no", "start_date", "end_date"]]
    events = keys.merge(raw["history"], on=["plan", "person_id"])
    events["day"] = (pd.to_datetime(events["event_date"]) - events["start_date"]).dt.days
    last = (events["end_date"] - events["start_date"]).dt.days.fillna(310)
    during = events[(events["day"] >= 0) & (events["day"] <= last)]
    before = events[events["day"] < 0]
    key = ["plan", "person_id", "preg_no"]
    index = pd.MultiIndex.from_frame(f[key])

    def of(rows, kind):
        return rows[rows["kind"] == kind].groupby(key)["day"]

    def column(grouped, fill):
        return grouped.reindex(index).fillna(fill).to_numpy()

    f["earlier"] = column(of(before, "earlier birth").size(), 0).astype(int)
    f["earlier_early"] = (column(of(before, "earlier early birth").size(), 0) > 0).astype(int)
    f["twins"] = (column(of(during, "twins").size(), 0) > 0).astype(int)
    f["bp_day"] = column(of(during, "high blood pressure").min(), np.inf).astype(float)
    f["diab_day"] = column(of(during, "diabetes").min(), np.inf).astype(float)
    er = of(during, "emergency visit").apply(tuple).reindex(index)
    f["er_days"] = [v if isinstance(v, tuple) else () for v in er]
    return f.drop(columns=["birth_date", "distance_km"])
