"""Two DuckDB databases: Clarity, and the warehouse copy the nightly load made from it."""

import threading
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import duckdb

HERE = Path(__file__).parent
SAMPLE_SQL = (HERE / "sample_report.sql").read_text()
CONTROL_SQL = (HERE / "control.sql").read_text()
LOCAL_TZ = "America/Chicago"
QUERY_SECONDS = 4
MAX_ROWS = 20_000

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


def _database(data: Dataset):
    con = duckdb.connect(":memory:", config={"memory_limit": "64MB", "threads": 1, "temp_directory": ""})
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


def _lock(con):
    con.execute("SET autoinstall_known_extensions = false; SET autoload_known_extensions = false")
    con.execute("SET enable_external_access = false; SET lock_configuration = true")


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
        self.warehouse_db = _database(warehouse)
        # Clarity keeps hospital local time. This load writes every timestamp in UTC.
        self.warehouse_db.execute(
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
        for r in _dicts(self.warehouse_db.execute(both.format(a="UTC", b=LOCAL_TZ))):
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
        _lock(self.clarity_db)
        _lock(self.warehouse_db)
        self._slots = threading.BoundedSemaphore(2)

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

    def _apply_repairs(self, cur, repairs: frozenset[str]):
        """Repairs live in this connection's temporary tables, so no visitor changes another's warehouse."""
        if not repairs:
            return
        for table in ("PAT_ENC_HSP", *CHILD_COLUMNS):
            cur.execute(f"CREATE TEMP TABLE {table} AS SELECT * FROM main.{table}")
        if "replay" in repairs:
            csns = self.replay_csns()
            rows = [self.clarity[c] for c in csns]
            accounts = [r["HSP_ACCOUNT_ID"] for r in rows]
            utc = {"HOSP_ADMSN_TIME": "ADM_UTC", "HOSP_DISCH_TIME": "DIS_UTC", "UPDATE_DATE": "UPD_UTC"}
            for table, key, keys, new in [
                ("PAT_ENC_HSP", "PAT_ENC_CSN_ID", csns, [tuple(r[utc.get(c, c)] for c in ENC_COLUMNS) for r in rows]),
                (
                    "HSP_ATND_PROV",
                    "PAT_ENC_CSN_ID",
                    csns,
                    [a for a in self.clarity_data.attendings if a[0] in set(csns)],
                ),
                (
                    "HSP_ACCT_DX_LIST",
                    "HSP_ACCOUNT_ID",
                    accounts,
                    [d for d in self.clarity_data.diagnoses if d[0] in set(accounts)],
                ),
            ]:
                cur.execute(f"DELETE FROM temp.{table} WHERE list_contains(?::BIGINT[], {key})", [keys])
                _insert(cur, f"temp.{table}", TABLE_COLUMNS[table], new)
        if "purge" in repairs:
            cur.execute(
                "DELETE FROM temp.PAT_ENC_HSP WHERE list_contains(?::BIGINT[], PAT_ENC_CSN_ID)", [self.purge_csns()]
            )

    @contextmanager
    def _slot(self):
        if not self._slots.acquire(timeout=QUERY_SECONDS * 3):
            raise Refused("Other queries are still running. Try again in a few seconds.")
        try:
            yield
        finally:
            self._slots.release()

    def run_report(self, sql: str, params: dict, repairs: frozenset[str]) -> list[dict]:
        if not sql.strip():
            raise Refused("The report SQL is empty.")
        with self._slot():
            cur = self.warehouse_db.cursor()
            timer = threading.Timer(QUERY_SECONDS, cur.interrupt)
            try:
                statements = cur.extract_statements(sql)
                if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
                    raise Refused("Send one SELECT statement. Nothing else is run.")
                named = {p.upper(): p for p in statements[0].named_parameters}
                unknown = sorted(set(named) - set(params))
                if unknown:
                    raise Refused(f"Unknown variable ${unknown[0]}. Use $PERIOD_START and $PERIOD_END.")
                self._apply_repairs(cur, repairs)
                text = statements[0].query.strip().rstrip(";")
                timer.start()
                cur.execute(f"SELECT * FROM ({text}\n) LIMIT {MAX_ROWS + 1}", {p: params[u] for u, p in named.items()})
                rows = _dicts(cur)
            except duckdb.InterruptException:
                raise Refused(f"The query was stopped after {QUERY_SECONDS} seconds.") from None
            except duckdb.OutOfMemoryException:
                raise Refused("Out of memory. Visitors share it, so make the query smaller or try again.") from None
            except duckdb.Error as e:
                raise Refused(str(e)) from None
            finally:
                timer.cancel()
                cur.close()
        if len(rows) > MAX_ROWS:
            raise Refused(f"The query returns more than {MAX_ROWS:,} rows. A month has a few hundred discharges.")
        return rows
