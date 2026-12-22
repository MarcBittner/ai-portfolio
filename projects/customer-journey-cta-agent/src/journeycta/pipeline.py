"""Load the source extracts into one account model; anything that cannot be matched is quarantined, not guessed."""

import json
import sqlite3
from datetime import UTC, datetime
from urllib.parse import urlparse

SOURCES = ("crm", "support", "success", "training", "onboarding")
STALE_AFTER_HOURS = 48

SCHEMA = """
CREATE TABLE IF NOT EXISTS account(id TEXT PRIMARY KEY, name TEXT, domain TEXT UNIQUE, arr INTEGER,
  renewal_date TEXT, stage TEXT, owner TEXT);
CREATE TABLE IF NOT EXISTS record(source TEXT, record_id TEXT, account_id TEXT REFERENCES account(id), body TEXT,
  as_of TEXT, PRIMARY KEY(source, record_id));
CREATE TABLE IF NOT EXISTS quarantine(source TEXT, record_id TEXT, reason TEXT, PRIMARY KEY(source, record_id));
CREATE TABLE IF NOT EXISTS cta(id INTEGER PRIMARY KEY, key TEXT UNIQUE, account_id TEXT, type TEXT,
  priority TEXT, playbook TEXT, owner TEXT, due_date TEXT, summary TEXT, summary_by TEXT, evidence TEXT,
  status TEXT, note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS delivery(cta_key TEXT, target TEXT, external_id TEXT, payload TEXT,
  PRIMARY KEY(cta_key, target));
CREATE TABLE IF NOT EXISTS sync_log(source TEXT PRIMARY KEY, synced_at TEXT, loaded INTEGER, held INTEGER);
"""

ID_FIELD = {"support": "CaseNumber", "success": "Gsid", "training": "enrollmentId", "onboarding": "planId"}


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def domain_of(source: str, row: dict) -> str:
    if source == "support":
        return row["account_domain"]
    if source == "training":
        return row["learnerEmail"].rsplit("@", 1)[-1]
    if source == "onboarding":
        return row["accountDomain"]
    return ""


def load(db: sqlite3.Connection, extracts: dict, only: str | None = None) -> None:
    """Upserts on (source, record id), so running it twice changes nothing."""
    now = datetime.now(UTC).isoformat(timespec="seconds")
    for row in extracts["crm"] if only in (None, "crm") else []:
        domain = urlparse(row["Website"]).hostname.removeprefix("www.")
        db.execute("INSERT OR REPLACE INTO account VALUES(?,?,?,?,?,?,?)",
                   (row["Id"], row["Name"], domain, row["ARR__c"], row["RenewalDate__c"], row["JourneyStage__c"],
                    row["OwnerEmail"]))
    if only in (None, "crm"):
        db.execute("INSERT OR REPLACE INTO sync_log VALUES('crm',?,?,0)", (now, len(extracts["crm"])))
    by_domain = {r["domain"]: r["id"] for r in db.execute("SELECT id, domain FROM account")}
    known = set(by_domain.values())
    for source in SOURCES[1:]:
        if only not in (None, source):
            continue
        loaded = held = 0
        for row in extracts[source]:
            record_id = row[ID_FIELD[source]]
            if source == "success":
                account_id = row["SfdcAccountId"] if row["SfdcAccountId"] in known else None
                why = f"Unknown Salesforce id {row['SfdcAccountId']}"
                as_of = row["LastSyncedAt"]
            else:
                account_id = by_domain.get(domain_of(source, row))
                why = f"No account owns the domain {domain_of(source, row)}"
                as_of = now
            if account_id:
                db.execute("INSERT INTO record VALUES(?,?,?,?,?) ON CONFLICT(source, record_id) DO UPDATE SET "
                           "account_id=excluded.account_id, body=excluded.body, as_of=max(as_of, excluded.as_of)",
                           (source, record_id, account_id, json.dumps(row), as_of))
                loaded += 1
            else:
                db.execute("INSERT OR REPLACE INTO quarantine VALUES(?,?,?)", (source, record_id, why))
                held += 1
        db.execute("INSERT OR REPLACE INTO sync_log VALUES(?,?,?,?)", (source, now, loaded, held))
    db.commit()


def age_hours(iso: str) -> float:
    return (datetime.now(UTC) - datetime.fromisoformat(iso)).total_seconds() / 3600
