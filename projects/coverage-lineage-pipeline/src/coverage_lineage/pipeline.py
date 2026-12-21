import hashlib
import json
import sqlite3
from datetime import date, datetime

from .feeds import FEEDS, REFERENCE

SCHEMA = """
CREATE TABLE raw(id INTEGER PRIMARY KEY, source TEXT, line INTEGER, payload TEXT, sha256 TEXT);
CREATE TABLE ref(code TEXT, canonical TEXT, valid_from TEXT, valid_to TEXT, version INTEGER);
CREATE TABLE coverage(id INTEGER PRIMARY KEY, raw_id INTEGER, policy_id TEXT, insured TEXT, coverage_type TEXT,
  limit_usd REAL, deductible_usd REAL, effective TEXT, expires TEXT, ref_version INTEGER, status TEXT);
CREATE TABLE dq(id INTEGER PRIMARY KEY, raw_id INTEGER, rule TEXT, severity TEXT, detail TEXT);
CREATE TABLE lineage(coverage_id INTEGER, field TEXT, raw_field TEXT, raw_value TEXT, transform TEXT);
"""


def _money(v) -> float | None:
    if v in (None, ""):
        return None
    return float(str(v).replace(",", ""))


def _date(v: str) -> str:
    v = str(v)
    return datetime.strptime(v, "%Y%m%d").date().isoformat() if v.isdigit() and len(v) == 8 else v


def extract(source: str, r: dict) -> dict:
    """Map one raw record to canonical fields, each with (raw field, raw value, transform)."""
    if source == "carrier_a_csv":
        m = {"policy_id": ("policy", "copy"), "insured": ("insured", "copy"), "code": ("cov", "copy"),
             "limit_usd": ("limit", "parse number"), "deductible_usd": ("ded", "parse number"),
             "effective": ("eff", "copy"), "expires": ("exp", "copy")}
        raw = r
    elif source == "carrier_b_json":
        raw = {**r, "from": r["period"]["from"], "to": r["period"]["to"]}
        m = {"policy_id": ("pol_no", "copy"), "insured": ("named_insured", "copy"), "code": ("coverage_code", "copy"),
             "limit_usd": ("limit_usd", "copy number"), "deductible_usd": ("deductible_usd", "copy number"),
             "effective": ("from", "flatten period"), "expires": ("to", "flatten period")}
    else:
        raw = r
        m = {"policy_id": ("PolicyNumber", "copy"), "insured": ("InsuredName", "copy"), "code": ("CoverageCd", "copy"),
             "limit_usd": ("LimitAmt", "strip commas, parse"), "deductible_usd": ("DeductAmt", "strip commas, parse"),
             "effective": ("EffDt", "YYYYMMDD to ISO"), "expires": ("ExpDt", "YYYYMMDD to ISO")}
    out = {}
    for k, (rf, tf) in m.items():
        v = raw[rf]
        if k in ("limit_usd", "deductible_usd"):
            val = _money(v)
        elif k in ("effective", "expires"):
            val = _date(v)
        else:
            val = v
        out[k] = (val, rf, v, tf)
    return out


def resolve(db: sqlite3.Connection, code: str, as_of: str):
    return db.execute(
        "SELECT canonical, version FROM ref WHERE code=? AND valid_from<=? AND (valid_to IS NULL OR ?<valid_to)",
        (code, as_of, as_of)).fetchone()


def run(as_of: str | None = None) -> sqlite3.Connection:
    """Build the whole store from the feeds. as_of picks which reference-data version applies."""
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.executescript(SCHEMA)
    db.executemany("INSERT INTO ref VALUES(?,?,?,?,?)", REFERENCE)
    for source, rows in FEEDS.items():
        for line, r in enumerate(rows, 1):
            payload = json.dumps(r, sort_keys=True)
            raw_id = db.execute("INSERT INTO raw(source,line,payload,sha256) VALUES(?,?,?,?)",
                                (source, line, payload, hashlib.sha256(payload.encode()).hexdigest())).lastrowid
            f = extract(source, r)
            v = {k: t[0] for k, t in f.items()}
            day = as_of or v["effective"]
            ref = resolve(db, v["code"], day)
            issues = []
            if ref is None:
                issues.append(("code_mapped", "error", f"no reference mapping for {v['code']!r} on {day}"))
            if v["limit_usd"] is None or v["limit_usd"] <= 0:
                issues.append(("limit_positive", "error", f"limit {v['limit_usd']}"))
            if v["deductible_usd"] is None:
                issues.append(("deductible_present", "warn", "deductible missing; stored as null"))
            if date.fromisoformat(v["expires"]) <= date.fromisoformat(v["effective"]):
                issues.append(("period_valid", "error", f"expires {v['expires']} not after effective {v['effective']}"))
            status = "rejected" if any(i[1] == "error" for i in issues) else "published"
            cid = db.execute(
                "INSERT INTO coverage(raw_id,policy_id,insured,coverage_type,limit_usd,deductible_usd,effective,expires,"
                "ref_version,status) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (raw_id, v["policy_id"], v["insured"], ref[0] if ref else None, v["limit_usd"], v["deductible_usd"],
                 v["effective"], v["expires"], ref[1] if ref else None, status)).lastrowid
            for k, (_, rf, rv, tf) in f.items():
                db.execute("INSERT INTO lineage VALUES(?,?,?,?,?)", (cid, k, rf, str(rv), tf))
            if ref:
                db.execute("INSERT INTO lineage VALUES(?,?,?,?,?)",
                           (cid, "coverage_type", "code", v["code"], f"reference v{ref[1]} as of {day}"))
            for rule, sev, detail in issues:
                db.execute("INSERT INTO dq(raw_id,rule,severity,detail) VALUES(?,?,?,?)", (raw_id, rule, sev, detail))
    db.commit()
    return db


def coverage_rows(db, status="published"):
    cur = db.execute(
        "SELECT c.id, r.source, r.line, c.policy_id, c.insured, c.coverage_type, c.limit_usd, c.deductible_usd, "
        "c.effective, c.expires, c.ref_version, c.status FROM coverage c JOIN raw r ON r.id=c.raw_id "
        "WHERE (?='all' OR c.status=?) ORDER BY c.id", (status, status))
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, x, strict=True)) for x in cur.fetchall()]


def trace(db, cid: int):
    row = db.execute(
        "SELECT c.*, r.source, r.line, r.payload, r.sha256 FROM coverage c JOIN raw r ON r.id=c.raw_id WHERE c.id=?",
        (cid,))
    cols = [d[0] for d in row.description]
    c = row.fetchone()
    if not c:
        return None
    c = dict(zip(cols, c, strict=True))
    lin = [dict(zip(("field", "raw_field", "raw_value", "transform"), x, strict=True)) for x in db.execute(
        "SELECT field, raw_field, raw_value, transform FROM lineage WHERE coverage_id=? ORDER BY rowid", (cid,))]
    dq = [dict(zip(("rule", "severity", "detail"), x, strict=True)) for x in db.execute(
        "SELECT rule, severity, detail FROM dq WHERE raw_id=?", (c["raw_id"],))]
    return {"coverage_id": cid, "status": c["status"],
            "source": {"feed": c["source"], "line": c["line"], "sha256": c["sha256"], "payload": json.loads(c["payload"])},
            "lineage": lin, "quality": dq}


def quality_summary(db):
    total = db.execute("SELECT COUNT(*) FROM raw").fetchone()[0]
    by_rule = [dict(zip(("rule", "severity", "failures"), x, strict=True)) for x in db.execute(
        "SELECT rule, severity, COUNT(*) FROM dq GROUP BY rule, severity ORDER BY 3 DESC")]
    pub = db.execute("SELECT COUNT(*) FROM coverage WHERE status='published'").fetchone()[0]
    per_source = [dict(zip(("feed", "records", "published"), x, strict=True)) for x in db.execute(
        "SELECT r.source, COUNT(*), SUM(c.status='published') FROM coverage c JOIN raw r ON r.id=c.raw_id GROUP BY r.source")]
    return {"records_in": total, "published": pub, "rejected": total - pub, "by_rule": by_rule, "per_source": per_source}
