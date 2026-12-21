from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass

from .sources import Hubspot, RateLimited, Salesforce

MAX_RETRIES = 3


@dataclass
class Report:
    source: str
    mode: str
    pages: int = 0
    fetched: int = 0
    upserted: int = 0
    duplicates: int = 0
    rejected: int = 0
    retries: int = 0
    seconds: float = 0.0
    log: list[str] | None = None


def normalize_salesforce(r: dict) -> dict | None:
    mail = (r.get("Email") or "").strip().lower()
    if not mail:
        return None
    return {"ext_id": r["Id"], "email": mail, "name": r.get("Name"), "company": (r.get("Account") or {}).get("Name"), "modified": r["LastModifiedDate"]}


def normalize_hubspot(r: dict) -> dict | None:
    p = r["properties"]
    mail = (p.get("email") or "").strip().lower()
    if not mail:
        return None
    return {"ext_id": r["id"], "email": mail, "name": f"{p.get('firstname', '')} {p.get('lastname', '')}".strip(), "company": p.get("company"),
            "modified": p["hs_lastmodifieddate"]}


def with_retry(call: Callable[[], dict], report: Report, sleep: Callable[[float], None]) -> dict:
    for attempt in range(MAX_RETRIES + 1):
        try:
            return call()
        except RateLimited as e:
            if attempt == MAX_RETRIES:
                raise
            report.retries += 1
            report.log.append(f"page {report.pages + 1}: 429, waiting {e.retry_after}s (retry {attempt + 1}/{MAX_RETRIES})")
            sleep(e.retry_after)
    raise AssertionError("unreachable")


def pages(source: str, since: int, report: Report, sleep: Callable[[float], None], sf: Salesforce, hs: Hubspot):
    if source == "salesforce":
        cursor: int | None = 0
        while cursor is not None:
            page = with_retry(lambda c=cursor: sf.query(c, since), report, sleep)
            yield [normalize_salesforce(r) | {"_raw": r["Id"]} if normalize_salesforce(r) else None for r in page["records"]]
            cursor = None if page["done"] else page["nextCursor"]
    else:
        after: str | None = "0"
        while after is not None:
            page = with_retry(lambda a=after: hs.search(a, since), report, sleep)
            yield [normalize_hubspot(r) | {"_raw": r["id"]} if normalize_hubspot(r) else None for r in page["results"]]
            after = (page["paging"] or {}).get("next", {}).get("after") if page["paging"] else None


def run(db: sqlite3.Connection, source: str, mode: str, sf: Salesforce | None = None, hs: Hubspot | None = None,
        sleep: Callable[[float], None] = time.sleep) -> dict:
    sf, hs = sf or Salesforce(), hs or Hubspot()
    report = Report(source, mode, log=[])
    started = time.perf_counter()
    row = db.execute("SELECT watermark FROM sync_state WHERE source=?", (source,)).fetchone()
    since = row[0] if (mode == "incremental" and row) else 0
    report.log.append(f"{mode} sync, changed since {since}" if since else f"{mode} sync, all records")
    top = since
    seen: set[str] = set()
    for page in pages(source, since, report, sleep, sf, hs):
        report.pages += 1
        for rec in page:
            report.fetched += 1
            if rec is None:
                report.rejected += 1
                continue
            key = rec.pop("_raw")
            if key in seen:
                report.duplicates += 1
                continue
            seen.add(key)
            db.execute(
                "INSERT INTO contacts(source, ext_id, email, name, company, modified) VALUES (?,?,?,?,?,?) "
                "ON CONFLICT(source, ext_id) DO UPDATE SET email=excluded.email, name=excluded.name, company=excluded.company, modified=excluded.modified",
                (source, rec["ext_id"], rec["email"], rec["name"], rec["company"], rec["modified"]),
            )
            report.upserted += 1
            top = max(top, rec["modified"])
    db.execute("INSERT INTO sync_state(source, watermark) VALUES (?,?) ON CONFLICT(source) DO UPDATE SET watermark=excluded.watermark", (source, top))
    report.seconds = round(time.perf_counter() - started, 3)
    db.execute(
        "INSERT INTO sync_runs(source, mode, pages, fetched, upserted, duplicates, rejected, retries, seconds) VALUES (?,?,?,?,?,?,?,?,?)",
        (source, mode, report.pages, report.fetched, report.upserted, report.duplicates, report.rejected, report.retries, report.seconds),
    )
    db.commit()
    return asdict(report)
