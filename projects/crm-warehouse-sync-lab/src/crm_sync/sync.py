from __future__ import annotations

import re
import sqlite3
import time
from dataclasses import dataclass

from .sources import STAGE_MAP, HubSpot, Salesforce

HS_TO_CANON = {hs: sf.lower().replace(" ", "_") for sf, hs in STAGE_MAP.items()}
MAX_RETRIES = 4


@dataclass
class Stats:
    pages: int = 0
    fetched: int = 0
    inserted: int = 0
    updated: int = 0
    rejected: int = 0
    throttled: int = 0
    waited_s: int = 0
    reasons: dict | None = None


def canon_domain(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower()) + ".example"


def _account(db: sqlite3.Connection, domain: str, name: str) -> int:
    row = db.execute("SELECT account_id FROM accounts WHERE domain=?", (domain,)).fetchone()
    if row:
        return row[0]
    return db.execute("INSERT INTO accounts(domain,name) VALUES(?,?)", (domain, name.title())).lastrowid


def norm_salesforce(r: dict) -> dict | None:
    if not r.get("AccountName"):
        return None
    return {
        "source_id": r["Id"], "domain": canon_domain(r["AccountName"]), "account": r["AccountName"], "name": r["Name"],
        "stage": r["StageName"].lower().replace(" ", "_"), "amount": r["Amount"], "close_date": r["CloseDate"], "modified": r["SystemModstamp"],
    }


def norm_hubspot(r: dict) -> dict | None:
    p = r["properties"]
    if p["dealstage"] not in HS_TO_CANON:
        return None
    amount = float(p["amount"]) if p["amount"] else None
    dom = p["company_domain"]
    return {
        "source_id": r["id"], "domain": dom, "account": dom.removesuffix(".example"), "name": p["dealname"],
        "stage": HS_TO_CANON[p["dealstage"]], "amount": amount, "close_date": p["closedate"][:10], "modified": p["hs_lastmodifieddate"],
    }


def _call(fn, st: Stats):
    for attempt in range(MAX_RETRIES + 1):
        res = fn()
        if res["status"] != 429:
            return res
        st.throttled += 1
        st.waited_s += res["retry_after"] * 2**attempt
    raise RuntimeError("rate limit: gave up after retries")


def _upsert(db: sqlite3.Connection, source: str, rec: dict, st: Stats) -> None:
    acct = _account(db, rec["domain"], rec["account"])
    exists = db.execute("SELECT 1 FROM deals WHERE source=? AND source_id=?", (source, rec["source_id"])).fetchone()
    db.execute(
        "INSERT OR REPLACE INTO deals VALUES(?,?,?,?,?,?,?,?)",
        (source, rec["source_id"], acct, rec["name"], rec["stage"], rec["amount"], rec["close_date"], rec["modified"]),
    )
    if exists:
        st.updated += 1
    else:
        st.inserted += 1


def sync_source(db: sqlite3.Connection, source: str, api, full: bool, run: int) -> Stats:
    st = Stats(reasons={})
    row = db.execute("SELECT watermark FROM sync_state WHERE source=?", (source,)).fetchone()
    since = 0 if full or not row else row[0]
    mark = since
    cursor = None
    while True:
        if source == "salesforce":
            res = _call(lambda c=cursor: api.query(since, c or 0), st)
            records, cursor = res["records"], res["next"]
            more = not res["done"]
        else:
            res = _call(lambda c=cursor: api.search(since, c), st)
            records = res["results"]
            nxt = res["paging"]
            cursor, more = (nxt["next"]["after"] if nxt else None), bool(nxt)
        st.pages += 1
        for raw in records:
            st.fetched += 1
            rec = (norm_salesforce if source == "salesforce" else norm_hubspot)(raw)
            if rec is None:
                st.rejected += 1
                why = "no account on record" if source == "salesforce" else "unknown stage id"
                st.reasons[why] = st.reasons.get(why, 0) + 1
                continue
            _upsert(db, source, rec, st)
            mark = max(mark, rec["modified"])
        if not more:
            break
    db.execute("INSERT OR REPLACE INTO sync_state VALUES(?,?,?)", (source, mark, int(time.time())))
    db.execute("INSERT INTO sync_log VALUES(?,?,?,?,?,?,?,?)", (run, source, st.pages, st.fetched, st.inserted, st.updated, st.rejected, st.throttled))
    db.commit()
    return st


def run_sync(db: sqlite3.Connection, sf: Salesforce, hs: HubSpot, full: bool) -> dict:
    run = (db.execute("SELECT COALESCE(MAX(run),0) FROM sync_log").fetchone()[0]) + 1
    out = {}
    for name, api in (("salesforce", sf), ("hubspot", hs)):
        try:
            out[name] = vars(sync_source(db, name, api, full, run))
        except RuntimeError as e:
            db.rollback()
            out[name] = {"error": str(e)}
    out["run"] = run
    out["deals_total"] = db.execute("SELECT COUNT(*) FROM deals").fetchone()[0]
    out["accounts_total"] = db.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
    return out
