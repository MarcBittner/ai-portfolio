"""SQLite store and the invented practice it is filled with.

The database lives under TMPDIR and is rebuilt from a fixed seed whenever it is missing, so a
cold start after an idle stop shows the same board. Dates are kept relative to the day of the
rebuild, which keeps the appeal windows meaningful.
"""
import contextlib
import os
import random
import sqlite3
import threading
from datetime import date, timedelta
from pathlib import Path

from .scrub import npi_check_digit

SEED = 20260511
WRITE_LOCK = threading.Lock()

SCHEMA = """
CREATE TABLE payers (id INTEGER PRIMARY KEY, name TEXT, kind TEXT, appeal_window_days INTEGER);
CREATE TABLE providers (id INTEGER PRIMARY KEY, name TEXT, specialty TEXT, npi TEXT);
CREATE TABLE patients (id INTEGER PRIMARY KEY, name TEXT, dob TEXT, sex TEXT);
CREATE TABLE coverages (
  id INTEGER PRIMARY KEY, patient_id INTEGER, payer_id INTEGER, member_id TEXT,
  subscriber_name TEXT, subscriber_dob TEXT, relationship TEXT,
  active_from TEXT, active_to TEXT, verified_on TEXT);
CREATE TABLE reason_codes (
  key TEXT PRIMARY KEY, carc TEXT, rarc TEXT, description TEXT, fix_class TEXT,
  minutes INTEGER, appeals_worked INTEGER, appeals_overturned INTEGER);
CREATE TABLE cpt_rules (
  cpt TEXT PRIMARY KEY, description TEXT, allowed_modifiers TEXT, allowed_pos TEXT,
  mue_limit INTEGER, auth_required INTEGER, allowed_cents INTEGER);
CREATE TABLE claims (
  id INTEGER PRIMARY KEY, claim_number TEXT, claim_type TEXT, patient_id INTEGER, payer_id INTEGER,
  coverage_id INTEGER, provider_id INTEGER, dos TEXT, denial_date TEXT, billed_cents INTEGER,
  allowed_cents INTEGER, carc TEXT, rarc TEXT, remark TEXT, rendering_npi TEXT, prior_auth TEXT,
  status TEXT, status_note TEXT, closed_on TEXT);
CREATE TABLE claim_lines (
  id INTEGER PRIMARY KEY, claim_id INTEGER, position INTEGER, cpt TEXT, modifiers TEXT,
  units INTEGER, pos TEXT, dx_pointers TEXT, charge_cents INTEGER);
CREATE TABLE claim_diagnoses (id INTEGER PRIMARY KEY, claim_id INTEGER, position INTEGER, code TEXT);
CREATE TABLE audit (id INTEGER PRIMARY KEY, at TEXT, claim_id INTEGER, action TEXT, detail TEXT);
CREATE TABLE idempotency (key TEXT PRIMARY KEY, at TEXT, body TEXT);
CREATE INDEX claims_status ON claims(status);
CREATE INDEX lines_claim ON claim_lines(claim_id);
CREATE INDEX dx_claim ON claim_diagnoses(claim_id);
CREATE INDEX audit_claim ON audit(claim_id);
"""

PAYERS = [
    (1, "Northstar Health Plan", "Commercial", 90),
    (2, "Blue Ridge Mutual", "Commercial", 180),
    (3, "Statewide Care Plan", "Medicaid", 365),
    (4, "Meridian Senior Advantage", "Medicare Advantage", 120),
    (5, "Cascade Dental Trust", "Dental", 90),
]

CPT_RULES = [
    ("99213", "Office visit, established patient, low", "25,95", "11,02,10", 1, 0, 11200),
    ("99215", "Office visit, established patient, high", "25,95", "11,02,10", 1, 0, 21400),
    ("99232", "Hospital care, subsequent day", "25", "21,22", 1, 0, 9600),
    ("20610", "Joint injection, major joint", "RT,LT,50,59", "11,22,24", 2, 0, 8400),
    ("36415", "Blood draw by venipuncture", "", "11", 1, 0, 1900),
    ("97110", "Therapeutic exercise, each 15 minutes", "GP,59", "11,12", 4, 0, 3100),
    ("73721", "MRI, lower extremity joint, no contrast", "RT,LT,26,TC", "11,22", 1, 1, 46800),
    ("70553", "MRI, brain, with and without contrast", "26,TC", "11,22", 1, 1, 128400),
    ("93306", "Echocardiogram, complete with Doppler", "26,TC", "11,22", 1, 1, 54200),
    ("D2740", "Crown, porcelain or ceramic", "", "11", 1, 1, 98500),
]

REASON_CODES = [
    ("CO-16", "", "Claim lacks information needed for adjudication", "coverage", 9, 212, 141),
    ("CO-16", "N290", "Missing or invalid rendering provider identifier", "npi", 4, 48, 43),
    ("CO-16", "N382", "Missing or invalid patient identifier", "coverage", 9, 96, 67),
    ("CO-197", "", "Precertification or authorisation absent", "auth", 25, 61, 14),
    ("CO-27", "", "Expenses incurred after coverage ended", "coverage", 9, 88, 48),
    ("CO-4", "M80", "Procedure code inconsistent with the modifier used", "modifier", 5, 74, 61),
    ("CO-11", "", "Diagnosis inconsistent with the procedure", "diagnosis", 15, 50, 29),
    ("CO-151", "M53", "Information does not support this many services", "units", 12, 65, 39),
    ("CO-109", "N418", "Claim not covered by this payer, misrouted", "coverage", 12, 44, 29),
    ("CO-45", "", "Charge exceeds the fee schedule or contracted amount", "appeal", 45, 97, 0),
    ("CO-29", "", "Time limit for filing has expired", "appeal", 45, 140, 6),
    ("PR-204", "", "Not covered under the patient's current benefit plan", "appeal", 45, 118, 9),
]

REMARKS = {
    "CO-16": "CLAIM/SERVICE LACKS INFORMATION OR HAS SUBMISSION ERROR. RENDERING PROVIDER "
              "IDENTIFIER MISSING OR NOT ON FILE FOR THIS DATE OF SERVICE.",
    "CO-16|N290": "RENDERING PROVIDER IDENTIFIER IS MISSING OR INVALID.",
    "CO-16|N382": "PATIENT IDENTIFIER DOES NOT MATCH OUR RECORDS FOR THE SUBSCRIBER SUBMITTED.",
    "CO-197": "PRECERTIFICATION/AUTHORIZATION/NOTIFICATION ABSENT.",
    "CO-27": "EXPENSES INCURRED AFTER COVERAGE TERMINATED.",
    "CO-4|M80": "THE PROCEDURE CODE IS INCONSISTENT WITH THE MODIFIER USED.",
    "CO-11": "THE DIAGNOSIS IS INCONSISTENT WITH THE PROCEDURE.",
    "CO-151|M53": "PAYER DEEMS THE INFORMATION SUBMITTED DOES NOT SUPPORT THIS MANY SERVICES.",
    "CO-109|N418": "CLAIM NOT COVERED BY THIS PAYER/CONTRACTOR. MISROUTED CLAIM.",
    "CO-45": "CHARGE EXCEEDS FEE SCHEDULE/MAXIMUM ALLOWABLE OR CONTRACTED AMOUNT.",
    "CO-29": "THE TIME LIMIT FOR FILING HAS EXPIRED.",
    "PR-204": "THIS SERVICE IS NOT COVERED UNDER THE PATIENT'S CURRENT BENEFIT PLAN.",
}

FIRST = ["Dana", "Marcus", "Priya", "Owen", "Rosa", "Halima", "Tobias", "Lena", "Yusuf", "Nadia",
         "Caleb", "Imani", "Soren", "Esme", "Arjun", "Mira", "Felix", "Noor", "Dmitri", "Thea"]
LAST = ["Whitfield", "Okoro", "Lindqvist", "Varga", "Castellanos", "Abara", "Pham", "Novak",
        "Rahimi", "Beaumont", "Sandoval", "Kleiner", "Oyelaran", "Dusek", "Marchetti"]
PROVIDERS = [
    (1, "A. Rourke", "Family medicine"), (2, "B. Senna", "Orthopaedics"),
    (3, "C. Idowu", "Radiology"), (4, "D. Halvorsen", "Cardiology"),
    (5, "E. Mbeki", "Physical therapy"), (6, "F. Carrasco", "Family medicine"),
    (7, "G. Ebert", "Internal medicine"), (8, "H. Nakamura", "Dentistry"),
    (9, "I. Strand", "Radiology"), (10, "J. Oduya", "Orthopaedics"),
    (11, "K. Prentice", "Locum, family medicine"), (12, "L. Favreau", "Locum, radiology"),
]
NO_NPI_ON_FILE = {11, 12}
DIAGNOSES = ["M25.511", "M54.50", "E11.9", "I10", "J45.909", "R07.9", "K02.9", "G44.1", "M79.604"]


def npi_for(rng: random.Random) -> str:
    base = "1" + "".join(str(rng.randint(0, 9)) for _ in range(8))
    return base + str(npi_check_digit(base))


def db_path() -> Path:
    return Path(os.environ.get("DENIAL_DB")
                or Path(os.environ.get("TMPDIR", "/tmp")) / "denial-worklist.sqlite3")


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(db_path(), timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=10000")
    con.execute("PRAGMA foreign_keys=ON")
    return con


@contextlib.contextmanager
def session():
    """A connection that is always closed again."""
    con = connect()
    try:
        yield con
    finally:
        con.close()


def ensure() -> None:
    path = db_path()
    if path.exists() and path.stat().st_size > 0:
        with session() as con:
            if con.execute("SELECT name FROM sqlite_master WHERE name='claims'").fetchone():
                return
    reset()


def reset() -> None:
    with WRITE_LOCK:
        path = db_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ("", "-wal", "-shm"):
            Path(str(path) + suffix).unlink(missing_ok=True)
        con = connect()
        try:
            con.executescript(SCHEMA)
            _seed(con)
            con.commit()
        finally:
            con.close()


def _case(rng, key, patient, coverage, provider, cpt, dos, denial_date, defect, claim_no,
          payer_id=None):
    """One denied claim: the reason code it came back with, and the defect that really caused it."""
    rule = next(r for r in CPT_RULES if r[0] == cpt)
    modifiers = [rule[2].split(",")[0]] if rule[2] else []
    pos = rule[3].split(",")[0]
    units, dx_count, pointer = 1, rng.randint(1, 3), 1
    npi = provider["npi"] or ""
    prior_auth = f"AUTH-{rng.randint(10000, 99999)}" if rule[5] else ""
    coverage_id = coverage["id"]
    if defect == "npi":
        npi = "" if (not npi or rng.random() < 0.3) else npi[:9] + str((int(npi[9]) + 5) % 10)
    elif defect == "auth":
        prior_auth = ""
    elif defect == "modifier":
        modifiers = ["59"] if "59" not in rule[2].split(",") else ["26"]
    elif defect == "units":
        units = rule[4] + rng.randint(1, 3)
    elif defect == "dx":
        pointer = dx_count + 1
    allowed = rule[6]
    if defect == "units":
        allowed = rule[6] * units
    return {
        "claim_number": claim_no, "claim_type": "dental" if cpt.startswith("D") else
        ("institutional" if pos in ("21", "22") else "professional"),
        "patient_id": patient["id"], "payer_id": payer_id or coverage["payer_id"],
        "coverage_id": coverage_id,
        "provider_id": provider["id"], "dos": dos.isoformat(), "denial_date": denial_date.isoformat(),
        "billed_cents": int(allowed * rng.uniform(1.6, 2.4)), "allowed_cents": allowed,
        "carc": key.split("|")[0], "rarc": key.split("|")[1] if "|" in key else "",
        "remark": REMARKS[key], "rendering_npi": npi, "prior_auth": prior_auth,
        "status": "open", "status_note": "", "closed_on": None,
        "lines": [(1, cpt, ",".join(modifiers), units, pos, str(pointer), int(allowed * 1.9))],
        "diagnoses": [(i + 1, DIAGNOSES[rng.randrange(len(DIAGNOSES))]) for i in range(dx_count)],
    }


def _seed(con: sqlite3.Connection) -> None:
    rng = random.Random(SEED)
    today = date.today()
    con.executemany("INSERT INTO payers VALUES (?,?,?,?)", PAYERS)
    con.executemany("INSERT INTO cpt_rules VALUES (?,?,?,?,?,?,?)", CPT_RULES)
    con.executemany(
        "INSERT INTO reason_codes VALUES (?,?,?,?,?,?,?,?)",
        [(f"{c}|{r}" if r else c, c, r, d, f, m, w, o) for c, r, d, f, m, w, o in REASON_CODES])
    con.executemany("INSERT INTO providers VALUES (?,?,?,?)",
                    [(i, n, s, None if i in NO_NPI_ON_FILE else npi_for(rng)) for i, n, s in PROVIDERS])

    patients, coverages = [], []
    # Two people share a surname and one is a child on the other's plan: the identity trap.
    patients.append((1, "Dana Whitfield", "1979-03-14", "F"))
    patients.append((2, "Marcus Whitfield", "2011-06-22", "M"))
    for pid in range(3, 141):
        first, last = FIRST[rng.randrange(len(FIRST))], LAST[rng.randrange(len(LAST))]
        year = rng.randint(1941, 2016)
        patients.append((pid, f"{first} {last}",
                         date(year, rng.randint(1, 12), rng.randint(1, 28)).isoformat(),
                         rng.choice(["F", "M"])))
    con.executemany("INSERT INTO patients VALUES (?,?,?,?)", patients)

    def member(payer_id, n):
        return f"{'NSBRSCMSCD'[2 * (payer_id - 1):2 * payer_id]}{100000 + n}"

    coverages.append((1, 1, 1, member(1, 1), "Dana Whitfield", "1979-03-14", "self",
                      (today - timedelta(900)).isoformat(), None, (today - timedelta(40)).isoformat()))
    coverages.append((2, 2, 1, member(1, 2), "Dana Whitfield", "1979-03-14", "child",
                      (today - timedelta(900)).isoformat(), None, (today - timedelta(31)).isoformat()))
    next_id = 3
    for pid, *_ in patients[2:]:
        for payer_id in rng.sample([1, 2, 3, 4, 5], rng.choice([1, 1, 2])):
            name, dob = patients[pid - 1][1], patients[pid - 1][2]
            ended = rng.random() < 0.12
            coverages.append((
                next_id, pid, payer_id, member(payer_id, next_id), name, dob, "self",
                (today - timedelta(rng.randint(400, 1400))).isoformat(),
                (today - timedelta(rng.randint(30, 200))).isoformat() if ended else None,
                None if rng.random() < 0.12 else (today - timedelta(rng.randint(5, 260))).isoformat()))
            next_id += 1
    con.executemany("INSERT INTO coverages VALUES (?,?,?,?,?,?,?,?,?,?)", coverages)

    by_patient: dict[int, list] = {}
    for cov in coverages:
        by_patient.setdefault(cov[1], []).append(cov)
    provider_rows = {r["id"]: r for r in con.execute("SELECT * FROM providers")}
    patient_rows = {r["id"]: r for r in con.execute("SELECT * FROM patients")}

    def cov_dict(row):
        return {"id": row[0], "patient_id": row[1], "payer_id": row[2],
                "active_from": _date(row[7]), "active_to": _date(row[8])}

    cases: list[dict] = []
    counter = [49200]

    def add(key, patient_id, coverage, provider_id, cpt, dos_ago, denial_ago, defect, payer_id=None):
        counter[0] += 1
        cases.append(_case(rng, key, patient_rows[patient_id], coverage, provider_rows[provider_id],
                           cpt, today - timedelta(dos_ago), today - timedelta(denial_ago), defect,
                           f"C{counter[0]}", payer_id))

    # The claim at the top of the list tomorrow: a generic CO-16 whose remark names the real cause.
    add("CO-16", 1, cov_dict(coverages[0]), 3, "70553", 140, 89, "npi")
    # The identity trap: a child's claim filed under the parent's own member number as the patient.
    add("CO-16|N382", 2, cov_dict(coverages[0]), 1, "99215", 120, 70, "none")

    plan_mix = [
        ("CO-16|N290", "npi", 46), ("CO-16", "npi", 12), ("CO-197", "auth", 34),
        ("CO-27", "coverage_terminated", 22), ("CO-4|M80", "modifier", 29),
        ("CO-11", "dx", 31), ("CO-151|M53", "units", 27), ("CO-109|N418", "coverage_payer", 18),
        ("CO-45", "none", 44), ("CO-29", "none", 19), ("PR-204", "none", 26),
        ("CO-16|N382", "coverage_identity", 15),
    ]
    for key, defect, count in plan_mix:
        for _ in range(count):
            pid = rng.randint(3, 140)
            own = by_patient[pid]
            cov = cov_dict(rng.choice(own))
            payer_id = None
            dos_ago = None
            if defect == "coverage_terminated":
                ended = [c for c in own if c[8]]
                if not ended:
                    continue
                cov = cov_dict(rng.choice(ended))
                dos_ago = (today - cov["active_to"]).days - rng.randint(5, 40)
                if dos_ago < 1:
                    continue
            elif defect == "coverage_identity":
                other = rng.randint(3, 140)
                while other == pid:
                    other = rng.randint(3, 140)
                cov = cov_dict(rng.choice(by_patient[other]))
            elif defect == "coverage_payer":
                payer_id = rng.choice([p for p in (1, 2, 3, 4, 5) if p != cov["payer_id"]])
            pool = [r[0] for r in CPT_RULES
                    if (r[5] if key == "CO-197" else True)
                    and (r[0] != "D2740" or cov["payer_id"] == 5)]
            if defect == "units":
                pool = ["97110", "20610"]
            cpt = "36415" if (key == "CO-11" and rng.random() < 0.45) else rng.choice(pool)
            provider_id = rng.choice([11, 12]) if (defect == "npi" and rng.random() < 0.08) \
                else rng.randint(1, 10)
            denial_ago = rng.choice([rng.randint(2, 60), rng.randint(2, 60), rng.randint(61, 100),
                                     rng.randint(86, 92)])
            if dos_ago is None:
                dos_ago = denial_ago + rng.randint(20, 60)
            add(key, pid, cov, provider_id, cpt, dos_ago, denial_ago, defect, payer_id)

    # Four NPI claims also carry a second defect, so bulk work cannot finish them.
    npi_rows = [c for c in cases if c["carc"] == "CO-16" and c["rarc"] == "N290"]
    for case in npi_rows[:2]:
        case["coverage_id"] = coverages[0][0]
        case["patient_id"] = 2
        case["payer_id"] = 1
    for case in npi_rows[2:4]:
        line = case["lines"][0]
        rule = next(r for r in CPT_RULES if r[0] == line[1])
        case["lines"] = [(1, line[1], "59" if "59" not in rule[2] else "26", *line[3:])]

    for case in cases:
        cur = con.execute(
            "INSERT INTO claims (claim_number, claim_type, patient_id, payer_id, coverage_id,"
            " provider_id, dos, denial_date, billed_cents, allowed_cents, carc, rarc, remark,"
            " rendering_npi, prior_auth, status, status_note, closed_on)"
            " VALUES (:claim_number,:claim_type,:patient_id,:payer_id,:coverage_id,:provider_id,"
            ":dos,:denial_date,:billed_cents,:allowed_cents,:carc,:rarc,:remark,:rendering_npi,"
            ":prior_auth,:status,:status_note,:closed_on)",
            {k: v for k, v in case.items() if k not in ("lines", "diagnoses")})
        cid = cur.lastrowid
        con.executemany("INSERT INTO claim_lines (claim_id, position, cpt, modifiers, units, pos,"
                        " dx_pointers, charge_cents) VALUES (?,?,?,?,?,?,?,?)",
                        [(cid, *line) for line in case["lines"]])
        con.executemany("INSERT INTO claim_diagnoses (claim_id, position, code) VALUES (?,?,?)",
                        [(cid, *dx) for dx in case["diagnoses"]])


def _date(value) -> date | None:
    return date.fromisoformat(value) if value else None


def payers(con) -> dict[int, dict]:
    return {r["id"]: dict(r) for r in con.execute("SELECT * FROM payers")}


def reason_codes(con) -> dict[str, dict]:
    return {r["key"]: dict(r) for r in con.execute("SELECT * FROM reason_codes")}


def cpt_rules(con) -> dict[str, dict]:
    out = {}
    for r in con.execute("SELECT * FROM cpt_rules"):
        out[r["cpt"]] = {"cpt": r["cpt"], "description": r["description"],
                         "allowed_modifiers": [m for m in r["allowed_modifiers"].split(",") if m],
                         "allowed_pos": r["allowed_pos"].split(","), "mue_limit": r["mue_limit"],
                         "auth_required": bool(r["auth_required"]), "allowed_cents": r["allowed_cents"]}
    return out


def reason_key(carc: str, rarc: str) -> str:
    return f"{carc}|{rarc}" if rarc else carc


def code_for(codes: dict, carc: str, rarc: str) -> dict:
    return codes.get(reason_key(carc, rarc)) or codes[carc]


def claims(con, claim_id: int | None = None, status: str = "open") -> list[dict]:
    where, args = [], []
    if claim_id is not None:
        where, args = ["c.id = ?"], [claim_id]
    elif status:
        where, args = ["c.status = ?"], [status]
    sql = ("SELECT c.*, p.name AS patient_name, p.dob AS patient_dob, pr.name AS provider_name,"
           " pr.npi AS directory_npi, py.name AS payer_name, py.appeal_window_days,"
           " cov.member_id, cov.subscriber_name, cov.subscriber_dob, cov.relationship,"
           " cov.active_from, cov.active_to, cov.verified_on, cov.payer_id AS coverage_payer_id"
           " FROM claims c JOIN patients p ON p.id = c.patient_id"
           " JOIN providers pr ON pr.id = c.provider_id JOIN payers py ON py.id = c.payer_id"
           " LEFT JOIN coverages cov ON cov.id = c.coverage_id")
    if where:
        sql += " WHERE " + " AND ".join(where)
    rows = [dict(r) for r in con.execute(sql, args)]
    if not rows:
        return []
    ids = {r["id"] for r in rows}
    lines: dict[int, list] = {}
    for r in con.execute("SELECT * FROM claim_lines ORDER BY position"):
        if r["claim_id"] in ids:
            lines.setdefault(r["claim_id"], []).append(
                {"position": r["position"], "cpt": r["cpt"],
                 "modifiers": [m for m in r["modifiers"].split(",") if m], "units": r["units"],
                 "pos": r["pos"], "dx_pointers": [int(p) for p in r["dx_pointers"].split(",") if p],
                 "charge_cents": r["charge_cents"]})
    dxs: dict[int, list] = {}
    for r in con.execute("SELECT * FROM claim_diagnoses ORDER BY position"):
        if r["claim_id"] in ids:
            dxs.setdefault(r["claim_id"], []).append({"position": r["position"], "code": r["code"]})
    rules = cpt_rules(con)
    for r in rows:
        r["dos"] = _date(r["dos"])
        r["denial_date"] = _date(r["denial_date"])
        r["patient"] = {"name": r.pop("patient_name"), "dob": _date(r.pop("patient_dob"))}
        r["coverage"] = None if not r["coverage_id"] else {
            "id": r["coverage_id"], "member_id": r.pop("member_id"),
            "subscriber_name": r.pop("subscriber_name"),
            "subscriber_dob": _date(r.pop("subscriber_dob")), "relationship": r.pop("relationship"),
            "payer_id": r.pop("coverage_payer_id"), "active_from": _date(r.pop("active_from")),
            "active_to": _date(r.pop("active_to")), "verified_on": _date(r.pop("verified_on"))}
        r["lines"] = lines.get(r["id"], [])
        r["diagnoses"] = dxs.get(r["id"], [])
        r["cpt_rules"] = rules
    return rows


def coverages_for(con, patient_id: int) -> list[dict]:
    out = []
    for r in con.execute("SELECT c.*, p.name AS payer_name FROM coverages c"
                         " JOIN payers p ON p.id = c.payer_id WHERE c.patient_id = ? ORDER BY c.id",
                         (patient_id,)):
        out.append({"id": r["id"], "payer_id": r["payer_id"], "payer_name": r["payer_name"],
                    "member_id": r["member_id"], "subscriber_name": r["subscriber_name"],
                    "subscriber_dob": r["subscriber_dob"], "relationship": r["relationship"],
                    "active_from": r["active_from"], "active_to": r["active_to"],
                    "verified_on": r["verified_on"]})
    return out


def log(con, claim_id: int | None, action: str, detail: str) -> None:
    con.execute("INSERT INTO audit (at, claim_id, action, detail) VALUES (datetime('now'),?,?,?)",
                (claim_id, action, detail))


def audit_for(con, claim_id: int) -> list[dict]:
    return [dict(r) for r in con.execute(
        "SELECT at, action, detail FROM audit WHERE claim_id = ? ORDER BY id DESC LIMIT 12",
        (claim_id,))]
