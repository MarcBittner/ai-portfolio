"""Made-up hospital data: the old system, the practice copy and its restore on the new side."""

from __future__ import annotations

import random
import sqlite3
from pathlib import Path

from .sqlrun import connect, table_checksum

NOW = "2027-01-09 18:00"
COPIED_AT = "2027-01-09 14:00"
SWITCH_OFF_DAY = "2027-01-11"
ADDED_SINCE_COPY = 214
TOTAL_TABLES = 120
TOTAL_ROWS = 50_000

OLD_HOST = "pshr-old.brindlewick.example"
NEW1_HOST = "pshr-new1.brindlewick.example"
NEW2_HOST = "pshr-new2.brindlewick.example"
SHARED_HOST = "pshr.brindlewick.example"


def gateway_url(host: str) -> str:
    return f"http://{host}/PSIGW/PeopleSoftListeningConnector"


INSIDE_GATEWAY = "LOCAL"
OUTSIDE_GATEWAY = "OUTSIDE"

# node, name on screen, gateway definition, host
PARTNERS = [
    ("BW_BANK", "Bank", OUTSIDE_GATEWAY, "bank.example"),
    ("BW_TIMECLOCK", "Time clocks", INSIDE_GATEWAY, "clocks.brindlewick.example"),
    ("BW_BENEFITS", "Benefits system", INSIDE_GATEWAY, "benefits.brindlewick.example"),
    ("BW_TAXFILE", "Tax filing system", INSIDE_GATEWAY, "taxfile.brindlewick.example"),
    ("BW_DIRECTORY", "Sign-in directory", INSIDE_GATEWAY, "directory.brindlewick.example"),
    ("BW_LEDGER", "Finance ledger", INSIDE_GATEWAY, "ledger.brindlewick.example"),
]

# Columns the setup after a restore changes on purpose; the other checks read them.
CHANGED_ON_PURPOSE = {"PSGATEWAY": ["CONNURL"], "PSPRCSRQST": ["RUNSTATUS"]}

PAYFILE_JOB = "BW_PAYFILE"

WAITING_JOBS = [
    (PAYFILE_JOB, "PSUNX", "2027-01-14 06:00"),
    ("BW_TIMELOAD", "PSUNX", "2027-01-09 22:00"),
    ("BW_PAYCALC", "PSUNX", "2027-01-12 19:00"),
    ("BW_PAYCONF", "PSUNX", "2027-01-13 12:00"),
    ("BW_BENDED", "PSUNX2", "2027-01-11 05:00"),
    ("BW_TAXWTH", "PSUNX2", "2027-01-15 07:00"),
    ("BW_GLSEND", "PSUNX", "2027-01-15 18:00"),
    ("BW_DIRSYNC", "", "2027-01-10 01:00"),
    ("BW_ACCRUAL", "PSUNX2", "2027-01-10 02:00"),
    ("BW_SHIFTDIF", "PSUNX", "2027-01-11 04:00"),
    ("BW_NEWHIRE", "", "2027-01-10 03:00"),
    ("BW_GARNISH", "PSUNX", "2027-01-13 08:00"),
    ("BW_RETRO", "PSUNX2", "2027-01-12 09:00"),
    ("BW_LICENSE", "", "2027-01-11 06:00"),
    ("BW_ADVICE", "PSUNX", "2027-01-14 09:00"),
    ("BW_BANKREC", "PSUNX2", "2027-01-18 07:00"),
    ("BW_AUDITEXT", "PSUNX", "2027-01-16 23:00"),
]

OLD_SERVERS = [
    ("web", "old-web1", ""),
    ("application", "old-app1", ""),
    ("job server", "old-batch1", "PSUNX"),
    ("job server", "old-batch2", "PSUNX2"),
    ("database", "old-db1", ""),
]

NEW_SERVERS = [
    ("web", "new-web1", "FAULT-DOMAIN-1", "", ""),
    ("web", "new-web2", "FAULT-DOMAIN-2", "", ""),
    ("application", "new-app1", "FAULT-DOMAIN-1", "", ""),
    ("application", "new-app2", "FAULT-DOMAIN-2", "", ""),
    ("job server", "new-batch1", "FAULT-DOMAIN-1", "", "PSUNX"),
    ("job server", "new-batch2", "FAULT-DOMAIN-2", "", "PSUNX2"),
    ("database", "new-db1", "FAULT-DOMAIN-1", "PRIMARY", ""),
    ("database", "new-db2", "FAULT-DOMAIN-2", "STANDBY", ""),
]

ACCENTED = ["Núñez", "Béland", "Müller", "Lefèvre", "Gagné", "Söderström", "Peña", "Zoë", "Dvořák", "Hernández"]
PLAIN = ["Okafor", "Lindqvist", "Marsh", "Tanaka", "Brannigan", "Ocampo", "Iyer", "Whitfield", "Kowal", "Ferro"]
FIRST = ["Alex", "Sam", "Noor", "Robin", "Jules", "Kai", "Devon", "Mira", "Tobi", "Lee"]

PEOPLE_TABLES = [
    "PS_PERSONAL_DATA", "PS_NAMES", "PS_ADDRESSES", "PS_EMPLOYMENT", "PS_JOB", "PS_COMPENSATION", "PS_PAY_CHECK",
    "PS_PAY_EARNINGS", "PS_PAY_DEDUCTION", "PS_PAY_TAX", "PS_PAY_LINE", "PS_PAY_PAGE", "PS_DIR_DEPOSIT",
    "PS_HEALTH_BENEFIT", "PS_SAVINGS_PLAN", "PS_LEAVE_ACCRUAL", "PS_GENL_DEDUCTION", "PS_FED_TAX_DATA",
    "PS_STATE_TAX_DATA", "PS_EMAIL_ADDRESSES",
]
LOOKUP_TABLES = [
    "PS_DEPT_TBL", "PS_LOCATION_TBL", "PS_JOBCODE_TBL", "PS_COMPANY_TBL", "PS_PAYGROUP_TBL", "PS_EARNINGS_TBL",
    "PS_DEDUCTION_TBL", "PS_PAY_CALENDAR", "PS_BENEF_PLAN_TBL", "PS_SAL_PLAN_TBL", "PS_POSITION_DATA", "PS_SET_CNTRL_REC",
]
WORK_TABLE = "PS_BW_PAYCALC_WRK"
GROWING_TABLES = ["PS_BW_TIME_PUNCH", "PS_BW_SHIFT_SWAP", "PS_BW_SELF_SERVICE"]
SETTING_TABLES = ["PSGATEWAY", "PSMSGNODEDEFN", "CUT_NODE_ADDRESS", "PSIBRTNGDEFN", "PSPRCSRQST", "CUT_OLD_SERVER"]


def _filler_tables(count: int) -> list[str]:
    stems = ["ROSTER", "CRED", "BADGE", "SHIFT", "UNIT", "GRANT", "UNION", "STIPEND", "ONCALL", "TRAINING", "PARKING", "LOCKER"]
    kinds = ["TBL", "HIST", "DTL", "XREF", "LOG", "ASGN", "REQ", "APPR"]
    names = [f"PS_BW_{s}_{k}" for k in kinds for s in stems]
    return names[:count]


def _build_old(path: Path, seed: int) -> None:
    rng = random.Random(seed)
    db = connect(path)
    db.execute("BEGIN")
    filler = _filler_tables(
        TOTAL_TABLES - len(PEOPLE_TABLES) - len(LOOKUP_TABLES) - len(GROWING_TABLES) - len(SETTING_TABLES) - 1
    )
    db.execute("CREATE TABLE PSGATEWAY (CONNGATEWAYID TEXT, LOCAL_FLAG TEXT, CONNURL TEXT)")
    db.execute("CREATE TABLE PSMSGNODEDEFN (MSGNODENAME TEXT, DESCR TEXT, CONNGATEWAYID TEXT, LOCALNODE INTEGER)")
    db.execute("CREATE TABLE CUT_NODE_ADDRESS (MSGNODENAME TEXT, URL TEXT)")
    db.execute("CREATE TABLE PSIBRTNGDEFN (ROUTINGDEFNNAME TEXT, SENDERNODENAME TEXT, RECEIVERNODENAME TEXT, EFF_STATUS TEXT)")
    db.execute(
        "CREATE TABLE PSPRCSRQST (PRCSINSTANCE INTEGER, PRCSTYPE TEXT, PRCSNAME TEXT, SERVERNAMERQST TEXT, OPRID TEXT,"
        " RUNCNTLID TEXT, RUNDTTM TEXT, RUNSTATUS TEXT, OUTDEST TEXT)"
    )
    db.execute("CREATE TABLE CUT_OLD_SERVER (ROLE TEXT, HOST TEXT, PRCS_SERVER TEXT)")

    db.executemany(
        "INSERT INTO PSGATEWAY VALUES (?,?,?)",
        [(INSIDE_GATEWAY, "Y", gateway_url(OLD_HOST)), (OUTSIDE_GATEWAY, "N", gateway_url(OLD_HOST))],
    )
    db.execute("INSERT INTO PSMSGNODEDEFN VALUES ('PSFT_HR', 'This system', ?, 1)", (INSIDE_GATEWAY,))
    for node, name, gateway, host in PARTNERS:
        db.execute("INSERT INTO PSMSGNODEDEFN VALUES (?,?,?,0)", (node, name, gateway))
        db.execute("INSERT INTO CUT_NODE_ADDRESS VALUES (?, ?)", (node, f"http://{host}/inbound"))
        db.execute("INSERT INTO PSIBRTNGDEFN VALUES (?, 'PSFT_HR', ?, 'A')", (f"HR_TO_{node[3:]}", node))
    db.executemany("INSERT INTO CUT_OLD_SERVER VALUES (?,?,?)", OLD_SERVERS)

    instance = 48_200
    history = [name for name, _, _ in WAITING_JOBS]
    for i in range(400):
        instance += 1
        db.execute(
            "INSERT INTO PSPRCSRQST VALUES (?,?,?,?,?,?,?,?,?)",
            (instance, "Application Engine", rng.choice(history), rng.choice(["PSUNX", "PSUNX2"]), "BWBATCH", "NIGHTLY",
             f"2026-{rng.randint(10, 12)}-{1 + i % 28:02d} 02:00", "9", "/psft/interfaces/log"),
        )
    for name, server, when in WAITING_JOBS:
        instance += 1
        outdest = "/psft/interfaces/payfile.txt" if name == PAYFILE_JOB else "/psft/interfaces/out"
        db.execute(
            "INSERT INTO PSPRCSRQST VALUES (?,?,?,?,?,?,?,?,?)",
            (instance, "Application Engine", name, server, "BWBATCH", "PAYWEEK", when, "5", outdest),
        )

    people = 1600
    for table in PEOPLE_TABLES:
        if table == "PS_NAMES":
            db.execute("CREATE TABLE PS_NAMES (EMPLID TEXT, LAST_NAME TEXT, FIRST_NAME TEXT)")
            db.executemany(
                "INSERT INTO PS_NAMES VALUES (?,?,?)",
                [(f"BW{i:05d}", rng.choice(ACCENTED if i % 7 == 0 else PLAIN), rng.choice(FIRST)) for i in range(people)],
            )
            continue
        db.execute(f"CREATE TABLE {table} (EMPLID TEXT, EFFDT TEXT, SEQNO INTEGER, AMOUNT INTEGER)")
    for table in LOOKUP_TABLES + filler + GROWING_TABLES + [WORK_TABLE]:
        db.execute(f"CREATE TABLE {table} (EMPLID TEXT, EFFDT TEXT, SEQNO INTEGER, AMOUNT INTEGER)")

    fixed = sum(db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in SETTING_TABLES) + people
    open_tables = [t for t in PEOPLE_TABLES + LOOKUP_TABLES + filler + GROWING_TABLES if t != "PS_NAMES"]
    sizes = {t: 40 for t in LOOKUP_TABLES + filler}
    big = [t for t in open_tables if t not in sizes]
    rest = TOTAL_ROWS - fixed - sum(sizes.values())
    for i, table in enumerate(big):
        sizes[table] = rest // len(big) + (1 if i < rest % len(big) else 0)
    for table, size in sizes.items():
        db.executemany(
            f"INSERT INTO {table} VALUES (?,?,?,?)",
            [(f"BW{i % people:05d}", "2026-12-31", i, rng.randint(1, 500_000)) for i in range(size)],
        )
    db.execute("COMMIT")
    db.close()


def column_names(db: sqlite3.Connection, table: str, schema: str = "main") -> list[str]:
    return [row[1] for row in db.execute(f"PRAGMA {schema}.table_info({table})")]


def take_copy(old: Path, copy: Path) -> None:
    """The copy and the list of what is in it come from the same read transaction."""
    db = connect(old)
    db.execute("ATTACH DATABASE ? AS cp", (str(copy),))
    db.execute("BEGIN")
    db.execute("CREATE TABLE cp.CUT_COPY_LIST (TABLE_NAME TEXT, COLUMN_LIST TEXT, ROW_COUNT INTEGER, CHECKSUM INTEGER)")
    tables = [r[0] for r in db.execute("SELECT name FROM main.sqlite_master WHERE type = 'table' ORDER BY name")]
    for table in tables:
        db.execute(f"CREATE TABLE cp.{table} AS SELECT * FROM main.{table}")
        columns = [c for c in column_names(db, table) if c not in CHANGED_ON_PURPOSE.get(table, [])]
        count, checksum = table_checksum(db, table, columns)
        db.execute("INSERT INTO cp.CUT_COPY_LIST VALUES (?,?,?,?)", (table, ",".join(columns), count, checksum))
    db.execute("COMMIT")
    db.close()


def _work_goes_on(old: Path, seed: int, added: int) -> None:
    rng = random.Random(seed + 1)
    db = connect(old)
    db.execute("BEGIN")
    for i in range(added):
        db.execute(
            f"INSERT INTO {GROWING_TABLES[i % len(GROWING_TABLES)]} VALUES (?,?,?,?)",
            (f"BW{rng.randrange(1600):05d}", "2027-01-09", 100_000 + i, rng.randint(1, 500_000)),
        )
    db.execute("COMMIT")
    db.close()


def _set_up_new_side(new: Path) -> None:
    """What the team did after the restore. The gateway for partners outside was forgotten."""
    db = connect(new)
    db.execute("BEGIN")
    db.execute("UPDATE PSGATEWAY SET CONNURL = ? WHERE CONNGATEWAYID = ?", (gateway_url(SHARED_HOST), INSIDE_GATEWAY))
    db.execute("UPDATE PSPRCSRQST SET RUNSTATUS = '4' WHERE RUNSTATUS <> '9'")
    db.execute("CREATE TABLE CUT_NEW_SERVER (ROLE TEXT, HOST TEXT, FAULT_DOMAIN TEXT, DB_ROLE TEXT, PRCS_SERVER TEXT)")
    db.executemany("INSERT INTO CUT_NEW_SERVER VALUES (?,?,?,?,?)", NEW_SERVERS)
    db.execute("COMMIT")
    db.close()


def build(folder: Path, seed: int = 7, before_copy=None, added: int = ADDED_SINCE_COPY) -> tuple[Path, Path]:
    """Writes old.db and new.db. `before_copy(db)` changes the old system before the copy is taken."""
    folder.mkdir(parents=True, exist_ok=True)
    old, new = folder / "old.db", folder / "new.db"
    old.unlink(missing_ok=True)
    new.unlink(missing_ok=True)
    _build_old(old, seed)
    if before_copy:
        db = connect(old)
        before_copy(db)
        db.close()
    take_copy(old, new)
    _work_goes_on(old, seed, added)
    _set_up_new_side(new)
    return old, new
