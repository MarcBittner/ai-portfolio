"""Two DuckDB databases: Clarity, and the warehouse copy the nightly load made from it."""

import os
import pickle
import subprocess
import sys
import tempfile
import threading
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import duckdb

from .runner import lock

HERE = Path(__file__).parent
SAMPLE_SQL = (HERE / "sample_report.sql").read_text()
CONTROL_SQL = (HERE / "control.sql").read_text()
LOCAL_TZ = "America/Chicago"
QUERY_SECONDS = 4
MAX_ROWS = 20_000
TOO_SLOW = f"The query was stopped. It ran longer than {QUERY_SECONDS} seconds."
TOO_BIG = "The query was stopped. It needs more memory than one query may use here."

ENC_COLUMNS = {
    "PAT_ENC_CSN_ID": "BIGINT",
    "PAT_ID": "VARCHAR",
    "HSP_ACCOUNT_ID": "BIGINT",
    "DEPARTMENT_ID": "BIGINT",
    "ADT_PAT_CLASS_C": "INTEGER",
    "ADMIT_CONF_STAT_C": "INTEGER",
    "HOSP_ADMSN_TYPE_C": "INTEGER",
    "DISCH_DISP_C": "INTEGER",
    "HOSP_ADMSN_TIME": "TIMESTAMP",
    "HOSP_DISCH_TIME": "TIMESTAMP",
    "UPDATE_DATE": "TIMESTAMP",
}
CHILD_COLUMNS = {
    "HSP_ATND_PROV": {"PAT_ENC_CSN_ID": "BIGINT", "LINE": "INTEGER", "PROV_ID": "VARCHAR"},
    "HSP_ACCT_DX_LIST": {"HSP_ACCOUNT_ID": "BIGINT", "LINE": "INTEGER", "DX_ID": "BIGINT"},
}
SHARED_COLUMNS = {
    "PATIENT_3": {"PAT_ID": "VARCHAR", "IS_TEST_PAT_YN": "VARCHAR"},
    "CLARITY_DEP": {"DEPARTMENT_ID": "BIGINT", "DEPARTMENT_NAME": "VARCHAR"},
    "CLARITY_SER": {"PROV_ID": "VARCHAR", "PROV_NAME": "VARCHAR"},
    "CLARITY_EDG": {"DX_ID": "BIGINT", "DX_NAME": "VARCHAR"},
}
LOOKUPS = {
    "ZC_PAT_CLASS": ("ADT_PAT_CLASS_C", {101: "Inpatient", 103: "Emergency", 104: "Observation"}),
    "ZC_CONF_STAT": ("ADMIT_CONF_STAT_C", {1: "Confirmed", 3: "Canceled"}),
    "ZC_HOSP_ADMSN_TYPE": ("HOSP_ADMSN_TYPE_C", {1: "Emergency", 2: "Urgent", 3: "Elective (planned)"}),
    "ZC_DISCH_DISP": (
        "DISCH_DISP_C",
        {1: "Home", 2: "Transferred out", 3: "Skilled nursing", 6: "Home health", 7: "Against advice", 20: "Died"},
    ),
}
TABLE_COLUMNS = {
    "PAT_ENC_HSP": ENC_COLUMNS,
    **CHILD_COLUMNS,
    **SHARED_COLUMNS,
    **{t: {key: "INTEGER", "NAME": "VARCHAR"} for t, (key, _) in LOOKUPS.items()},
}


class Refused(Exception):
    """The request cannot be done, for a reason the reader can act on."""


@dataclass
class Dataset:
    stays: list[dict]
    attendings: list[tuple]
    diagnoses: list[tuple]
    shared: dict[str, list[tuple]]


@dataclass
class LoadRun:
    """One nightly run. It picks up rows with changed_from <= UPDATE_DATE < changed_to."""

    started: datetime
    changed_from: datetime
    changed_to: datetime
    status: str


def _insert(con, table, columns, rows):
    if not rows:
        return
    picks = ", ".join(f"unnest(?::{kind}[])" for kind in columns.values())
    con.execute(f"INSERT INTO {table} SELECT {picks}", [list(c) for c in zip(*rows, strict=True)])


def _database(data: Dataset, path=":memory:"):
    con = duckdb.connect(path, config={"memory_limit": "64MB", "threads": 1, "temp_directory": ""})
    # Snowflake's three-argument form, so one text runs in both.
    con.execute("CREATE MACRO CONVERT_TIMEZONE(src, tgt, ts) AS timezone(tgt, timezone(src, ts))")
    content = {
        "PAT_ENC_HSP": [tuple(r[c] for c in ENC_COLUMNS) for r in data.stays],
        "HSP_ATND_PROV": data.attendings,
        "HSP_ACCT_DX_LIST": data.diagnoses,
        **data.shared,
        **{t: list(names.items()) for t, (_, names) in LOOKUPS.items()},
    }
    for table, columns in TABLE_COLUMNS.items():
        con.execute(f"CREATE TABLE {table} ({', '.join(f'{c} {t}' for c, t in columns.items())})")
        _insert(con, table, columns, content[table])
    return con


def _dicts(cur):
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row, strict=True)) for row in cur.fetchall()]


@dataclass
class Warehouse:
    """The warehouse as one visitor sees it, after the load repairs that visitor ran."""

    stays: dict[int, dict]
    attending_lines: Counter
    accounts_coded: set[int]
    by_patient: dict[str, list[dict]]


class Store:
    def __init__(self, clarity: Dataset, warehouse: Dataset, runs: list[LoadRun], as_of: datetime):
        self.runs = runs
        self.as_of = as_of
        self.clarity_data = clarity
        self.clarity_db = _database(clarity)
        # A file, because each report query runs in a process of its own and opens it read only.
        self._folder = tempfile.TemporaryDirectory(prefix="tieout-")
        self.warehouse_path = str(Path(self._folder.name) / "warehouse.duckdb")
        loaded = _database(warehouse, self.warehouse_path)
        # Clarity keeps hospital local time. This load writes every timestamp in UTC.
        loaded.execute(
            "UPDATE PAT_ENC_HSP SET "
            + ", ".join(
                f"{c} = CONVERT_TIMEZONE('{LOCAL_TZ}', 'UTC', {c})" for c, t in ENC_COLUMNS.items() if t == "TIMESTAMP"
            )
        )
        both = (
            "SELECT *, CONVERT_TIMEZONE('{a}', '{b}', HOSP_ADMSN_TIME) AS ADM2, "
            "CONVERT_TIMEZONE('{a}', '{b}', HOSP_DISCH_TIME) AS DIS2, "
            "CONVERT_TIMEZONE('{a}', '{b}', UPDATE_DATE) AS UPD2 FROM PAT_ENC_HSP"
        )
        self.clarity: dict[int, dict] = {}
        self._as_loaded: dict[int, dict] = {}
        for r in _dicts(self.clarity_db.execute(both.format(a=LOCAL_TZ, b="UTC"))):
            adm, dis, upd = r.pop("ADM2"), r.pop("DIS2"), r.pop("UPD2")
            self.clarity[r["PAT_ENC_CSN_ID"]] = r | {"ADM_UTC": adm, "DIS_UTC": dis, "UPD_UTC": upd}
        for r in _dicts(loaded.execute(both.format(a="UTC", b=LOCAL_TZ))):
            adm, dis, upd = r.pop("ADM2"), r.pop("DIS2"), r.pop("UPD2")
            self._as_loaded[r["PAT_ENC_CSN_ID"]] = r | {
                "ADM_UTC": r["HOSP_ADMSN_TIME"],
                "DIS_UTC": r["HOSP_DISCH_TIME"],
                "UPD_UTC": r["UPDATE_DATE"],
                "HOSP_ADMSN_TIME": adm,
                "HOSP_DISCH_TIME": dis,
                "UPDATE_DATE": upd,
            }
        self.test_patients = {p for p, yn in clarity.shared["PATIENT_3"] if yn == "Y"}
        self.departments = dict(clarity.shared["CLARITY_DEP"])
        self._wh_attendings = warehouse.attendings
        self._wh_diagnoses = warehouse.diagnoses
        lock(self.clarity_db)
        loaded.close()
        self._slot = threading.BoundedSemaphore(1)

    def missed_run(self, changed: datetime) -> LoadRun | None:
        """The failed run that should have carried this change, if no other run covered it."""
        hits = [r for r in self.runs if r.changed_from <= changed < r.changed_to]
        if any(r.status == "SUCCESS" for r in hits):
            return None
        return hits[0] if hits else None

    def replay_csns(self) -> list[int]:
        return [csn for csn, r in self.clarity.items() if self.missed_run(r["UPDATE_DATE"])]

    def purge_csns(self) -> list[int]:
        return [csn for csn in self._as_loaded if csn not in self.clarity]

    def warehouse(self, repairs: frozenset[str]) -> Warehouse:
        stays = dict(self._as_loaded)
        atnd, dx = list(self._wh_attendings), list(self._wh_diagnoses)
        if "replay" in repairs:
            replayed = set(self.replay_csns())
            accounts = {self.clarity[c]["HSP_ACCOUNT_ID"] for c in replayed}
            stays |= {c: self.clarity[c] for c in replayed}
            atnd = [a for a in atnd if a[0] not in replayed] + [
                a for a in self.clarity_data.attendings if a[0] in replayed
            ]
            dx = [d for d in dx if d[0] not in accounts] + [d for d in self.clarity_data.diagnoses if d[0] in accounts]
        if "purge" in repairs:
            for csn in self.purge_csns():
                del stays[csn]
        by_patient = defaultdict(list)
        for r in stays.values():
            by_patient[r["PAT_ID"]].append(r)
        return Warehouse(stays, Counter(a[0] for a in atnd), {d[0] for d in dx}, by_patient)

    def control(self, params: dict) -> list[dict]:
        cur = self.clarity_db.cursor()
        try:
            return _dicts(cur.execute(CONTROL_SQL, params))
        finally:
            cur.close()

    def repair_steps(self, repairs: frozenset[str]) -> list[dict]:
        """What the repairs change, as rows to take out and rows to put in."""
        steps = []

        def step(table, key, keys, rows=()):
            kinds = list(TABLE_COLUMNS[table].values())
            steps.append({"table": table, "key": key, "keys": keys, "rows": list(rows), "kinds": kinds})

        if "replay" in repairs:
            csns = self.replay_csns()
            stays = [self.clarity[c] for c in csns]
            accounts = [r["HSP_ACCOUNT_ID"] for r in stays]
            utc = {"HOSP_ADMSN_TIME": "ADM_UTC", "HOSP_DISCH_TIME": "DIS_UTC", "UPDATE_DATE": "UPD_UTC"}
            step("PAT_ENC_HSP", "PAT_ENC_CSN_ID", csns, [tuple(r[utc.get(c, c)] for c in ENC_COLUMNS) for r in stays])
            step("HSP_ATND_PROV", "PAT_ENC_CSN_ID", csns, [a for a in self.clarity_data.attendings if a[0] in csns])
            coded = [d for d in self.clarity_data.diagnoses if d[0] in accounts]
            step("HSP_ACCT_DX_LIST", "HSP_ACCOUNT_ID", accounts, coded)
        if "purge" in repairs:
            step("PAT_ENC_HSP", "PAT_ENC_CSN_ID", self.purge_csns())
        return steps

    def run_report(self, sql: str, params: dict, repairs: frozenset[str]) -> list[dict]:
        if not sql.strip():
            raise Refused("The report SQL is empty.")
        job = {
            "path": self.warehouse_path,
            "steps": self.repair_steps(repairs),
            "sql": sql,
            "params": params,
            "seconds": QUERY_SECONDS,
            "max_rows": MAX_ROWS,
        }
        if not self._slot.acquire(timeout=QUERY_SECONDS * 5):
            raise Refused("Other queries are still running. Try again in a few seconds.")
        try:
            done = subprocess.run(
                [sys.executable, "-P", str(HERE / "runner.py")],
                input=pickle.dumps(job),
                # One malloc arena: a second one reserves 64 MB that the memory limit would count.
                env={"PATH": os.defpath, "MALLOC_ARENA_MAX": "1"},
                check=False,
                capture_output=True,
                timeout=QUERY_SECONDS * 2,
            )
        except subprocess.TimeoutExpired:
            raise Refused(TOO_SLOW) from None
        finally:
            self._slot.release()
        kind, content = pickle.loads(done.stdout) if done.returncode == 0 and done.stdout else ("memory", None)
        if kind == "rows":
            names, rows = content
            return [dict(zip(names, row, strict=True)) for row in rows]
        raise Refused({"slow": TOO_SLOW, "memory": TOO_BIG}.get(kind, content))
