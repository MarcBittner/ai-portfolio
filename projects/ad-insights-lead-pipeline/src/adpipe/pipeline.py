"""Daily load: pull a trailing window from the ads API, validate, upsert, then check."""

import sqlite3
from pathlib import Path

from . import source

HERE = Path(__file__).parent
SCHEMA = (HERE / "schema.sql").read_text()
MARTS = (HERE / "marts.sql").read_text()
MAX_ATTEMPTS = 5
CONTRACT = ("date_start", "ad_id", "ad_name", "campaign_name", "adset_name",
            "spend", "clicks", "impressions", "actions")
UPSERT = """
INSERT INTO fact_ad_day VALUES (:date, :ad_id, :ad_name, :campaign, :adset, :spend,
                                :impressions, :clicks, :leads, :run)
ON CONFLICT (date, ad_id) DO UPDATE SET
  spend = excluded.spend, impressions = excluded.impressions, clicks = excluded.clicks,
  leads = excluded.leads, loaded_on_run = excluded.loaded_on_run
"""


class ContractError(ValueError):
    pass


def parse(row: dict) -> dict:
    missing = [f for f in CONTRACT if f not in row]
    if missing:
        raise ContractError(f"missing field {', '.join(missing)}")
    leads = sum(int(a["value"]) for a in row["actions"] if a["action_type"] == "lead")
    return {
        "date": row["date_start"], "ad_id": row["ad_id"], "ad_name": row["ad_name"],
        "campaign": row["campaign_name"], "adset": row["adset_name"],
        "spend": float(row["spend"]), "impressions": int(row["impressions"]),
        "clicks": int(row["clicks"]), "leads": leads,
    }


def fetch(api: source.AdsApi, since: int, until: int, log: dict) -> list[dict]:
    """All pages. Rate limits wait as long as the API asks; server errors back off 2, 4, 8s.

    Waits are added to the log instead of slept, so the demo answers at once.
    """
    rows, after = [], 0
    while after is not None:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                page = api.insights(since, until, after)
                break
            except source.RateLimited as e:
                log["retries"].append(f"page at row {after}: rate limit, waited {e.wait}s")
                log["waited_s"] += e.wait
            except source.ServerError:
                wait = 2**attempt
                log["retries"].append(f"page at row {after}: server error, waited {wait}s")
                log["waited_s"] += wait
        else:
            raise RuntimeError(f"gave up on row {after} after {MAX_ATTEMPTS} attempts")
        log["pages"] += 1
        rows += page["data"]
        after = page["paging"]["after"]
    return rows


def load(db: sqlite3.Connection, api: source.AdsApi, run: int, window: int) -> dict:
    since, until = max(0, run - window), run - 1
    log = {"run": run, "date": source.day(run), "from": source.day(since),
           "to": source.day(until), "pages": 0, "rows": 0, "retries": [],
           "waited_s": 0, "quarantined": 0, "error": ""}
    for raw in fetch(api, since, until, log):
        try:
            row = parse(raw)
        except ContractError as e:
            log["quarantined"] += 1
            log["error"] = str(e)
            continue
        db.execute(UPSERT, row | {"run": run})
        log["rows"] += 1
    return log


def run_pipeline(runs: int, window: int, rate_limit=False, double_fire=False,
                 renamed_field=False) -> dict:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    logs = []
    for run in range(1, runs + 1):
        # A fault hits only today's run, so earlier days stay as they loaded.
        today = run == runs
        api = source.AdsApi(run, rate_limit and today, renamed_field and today)
        logs.append(load(db, api, run, window))

    values = {a["ad_id"]: a["value"] for a in source.ADS}
    for d in range(runs):
        for lead in source.visible_leads(d, runs):
            db.executemany("INSERT INTO stg_event VALUES (?, ?)",
                           source.events(lead, double_fire))
            db.execute("INSERT INTO crm_lead VALUES (?, ?, ?, ?, ?)",
                       (lead["event_id"], lead["ad_id"], lead["click_date"],
                        lead["score"], values[lead["ad_id"]]))
    return report(db, runs, logs)


def report(db: sqlite3.Connection, runs: int, logs: list[dict]) -> dict:
    stored = {r["date"]: r for r in db.execute(
        "SELECT date, SUM(spend) AS spend, SUM(leads) AS leads, MAX(loaded_on_run) AS run "
        "FROM fact_ad_day GROUP BY date")}
    days = []
    for d in range(runs):
        iso = source.day(d)
        s = stored.get(iso)
        now = len(source.visible_leads(d, runs))
        days.append({
            "date": iso,
            "spend": round(s["spend"], 2) if s else 0.0,
            "stored": s["leads"] if s else 0,
            "now": now,
            "missing": now - (s["leads"] if s else 0),
            "loaded_on": source.day(s["run"]) if s else None,
        })
    totals = {k: round(sum(x[k] for x in days), 2) for k in ("spend", "stored", "now", "missing")}
    # CPL only over days whose spend made it in, so a quarantined day cannot flatter it.
    priced_now = sum(x["now"] for x in days if x["loaded_on"])
    totals["cpl_stored"] = round(totals["spend"] / totals["stored"], 2)
    totals["cpl_now"] = round(totals["spend"] / priced_now, 2)
    adsets = [dict(r) for r in db.execute(MARTS)]
    for rank, row in enumerate(sorted(adsets, key=lambda r: r["cpl"]), 1):
        row["cpl_rank"] = rank
    return {"days": days, "totals": totals, "adsets": adsets,
            "checks": checks(db, days, logs), "log": logs[-1], "sql": MARTS}


def checks(db: sqlite3.Connection, days: list[dict], logs: list[dict]) -> list[dict]:
    one = lambda q: db.execute(q).fetchone()[0]
    today = logs[-1]
    stale = [x for x in days if x["missing"]]
    raw, unique = one("SELECT COUNT(*) FROM stg_event"), one("SELECT COUNT(*) FROM dim_conversion")
    unmatched = one("SELECT COUNT(*) FROM crm_lead l LEFT JOIN dim_conversion c USING (event_id) "
                    "WHERE c.event_id IS NULL")
    server_only = one("SELECT COUNT(*) FROM (SELECT event_id FROM stg_event GROUP BY event_id "
                      "HAVING SUM(source = 'pixel') = 0)")

    def check(name, ok, detail):
        return {"name": name, "ok": ok, "detail": detail}

    return [
        check("Schema contract", not today["quarantined"],
              f"{today['quarantined']} rows quarantined: {today['error']}. Older values were kept."
              if today["quarantined"] else f"{today['rows']} rows matched the contract."),
        check("Freshness", bool(days[-1]["loaded_on"]),
              f"Newest day {days[-1]['date']} is loaded." if days[-1]["loaded_on"]
              else f"Newest day {days[-1]['date']} is not in the warehouse."),
        check("Matches Meta today", not stale,
              f"{len(stale)} days differ, {sum(x['missing'] for x in stale)} leads missing. "
              f"Oldest: {stale[0]['date']}." if stale else "Every day matches."),
        check("Pixel and server dedup", unmatched == 0,
              f"{raw} events became {unique} conversions; {server_only} seen by the server only."),
    ]
