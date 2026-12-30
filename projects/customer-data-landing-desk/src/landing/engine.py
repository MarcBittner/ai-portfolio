"""Column proposals, SQL models with data checks, the asset graph, monitoring and the handover text."""

import sqlite3
import statistics

from landing import data

REVIEW_AT = 0.85


class Refused(ValueError):
    pass


def _tokens(text):
    return set(text.lower().replace("/", " ").split())


def _score(column, names):
    words = _tokens(column)
    return max(len(words & _tokens(n)) / len(words | _tokens(n)) for n in names)


def proposals():
    out = []
    for feed, rows in data.FEEDS.items():
        best = {}
        for column in rows[0]:
            score, target = max((_score(column, n), t) for t, n in data.TARGETS[feed].items())
            best[column] = (target, score) if score >= 0.5 else ("ignore", score)
        claimed = [t for t, _ in best.values() if t != "ignore"]
        for column, (target, score) in best.items():
            rivals = claimed.count(target) if target != "ignore" else 0
            confidence = round(score / rivals, 2) if rivals else 1.0
            out.append({
                "key": f"{feed}.{column}", "feed": feed, "column": column, "target": target,
                "confidence": confidence, "review": confidence < REVIEW_AT,
                "samples": list(dict.fromkeys(r[column] for r in rows))[:3],
                "choices": [target, "ignore"] if target != "ignore" else ["ignore"],
            })
    return out


def _mapping(answers):
    cols = {p["key"]: p for p in proposals()}
    for key, value in answers.items():
        if key not in cols:
            raise Refused(f"mapping.{key}: no such column")
        if value not in cols[key]["choices"]:
            raise Refused(f"mapping.{key}: pick one of {', '.join(cols[key]['choices'])}")
    mapping = {f: {} for f in data.FEEDS}
    clashes, open_ = [], []
    for key, p in cols.items():
        value = answers.get(key, None if p["review"] else p["target"])
        if value is None:
            open_.append(key)
        elif value != "ignore":
            if value in mapping[p["feed"]]:
                clashes.append(key)
            mapping[p["feed"]][value] = p["column"]
    return mapping, open_, clashes


def _fixes(chosen):
    known = {f["id"]: f for f in data.FIXES}
    for key, value in chosen.items():
        if key not in known:
            raise Refused(f"fixes.{key}: no such issue")
        if value not in known[key]["choices"]:
            raise Refused(f"fixes.{key}: pick one of {', '.join(known[key]['choices'])}")
    return chosen


def _load(db, mapping, fixes):
    for feed, rows in data.FEEDS.items():
        columns = list(data.TARGETS[feed])
        db.execute(f"CREATE TABLE stg_{feed} ({', '.join(columns)})")
        if feed == "travel" and fixes.get("duplicate") == "drop":
            rows = [r for i, r in enumerate(rows) if r not in rows[:i]]
        for row in rows:
            values = {t: row[c] for t, c in mapping[feed].items()}
            if "amount" in values:
                values["amount"] = float(values["amount"])
            if values.get("currency") == "EURO" and fixes.get("currency") == "map":
                values["currency"] = "EUR"
            if values.get("cost_centre") == "CC-470" and feed == "org" and fixes.get("orphan", "keep") != "keep":
                values["parent"] = fixes["orphan"]
            db.execute(f"INSERT INTO stg_{feed} VALUES ({', '.join('?' * len(columns))})",
                       [values.get(c) for c in columns])
    db.execute("CREATE TABLE fx (currency TEXT, usd REAL)")
    db.executemany("INSERT INTO fx VALUES (?, ?)", data.RATES.items())


DIM_ORG = """CREATE TABLE dim_org AS
WITH RECURSIVE tree(cost_centre, name, unit, path) AS (
  SELECT cost_centre, name, name, name FROM stg_org WHERE parent = ''
  UNION ALL
  SELECT o.cost_centre, o.name,
         CASE WHEN t.path = t.unit THEN o.name ELSE t.unit END, t.path || ' > ' || o.name
  FROM stg_org o JOIN tree t ON o.parent = t.cost_centre)
SELECT * FROM tree"""

FCT_SPEND = """CREATE TABLE fct_spend AS
SELECT 'booking' AS source, booking_id AS id, employee_id, spend_date, lower(category) AS category,
       amount, currency FROM stg_travel
UNION ALL
SELECT 'card', c.txn_id, c.employee_id, c.spend_date,
       CASE c.category WHEN 'Restaurants' THEN 'meals' WHEN 'Taxi' THEN 'ground'
            WHEN 'Airlines' THEN 'air' ELSE 'other' END, c.amount, c.currency
FROM stg_card c
WHERE coalesce(c.ticket, '') NOT IN (SELECT booking_id FROM stg_travel WHERE booking_id IS NOT NULL)
UNION ALL
SELECT 'claim', x.claim_id, x.employee_id, x.spend_date,
       CASE x.category WHEN 'Meals' THEN 'meals' WHEN 'Taxi' THEN 'ground' ELSE 'other' END,
       x.amount, x.currency
FROM stg_expense x
WHERE NOT EXISTS (SELECT 1 FROM stg_card c WHERE c.employee_id = x.employee_id
                  AND c.spend_date = x.spend_date AND c.amount = x.amount)"""

PAID_TWICE = """SELECT x.claim_id, c.txn_id, x.employee_id, x.amount, x.currency
FROM stg_expense x JOIN stg_card c
  ON c.employee_id = x.employee_id AND c.spend_date = x.spend_date AND c.amount = x.amount
ORDER BY x.claim_id"""

REPORT = """SELECT d.unit, s.category, round(sum(s.amount * fx.usd), 2) AS usd
FROM fct_spend s
JOIN stg_hr h ON h.employee_id = s.employee_id
JOIN dim_org d ON d.cost_centre = h.cost_centre
JOIN fx ON fx.currency = s.currency
GROUP BY d.unit, s.category ORDER BY d.unit, s.category"""

ASSETS = [
    ("stg_hr", []), ("stg_org", []), ("stg_travel", []), ("stg_card", []), ("stg_expense", []),
    ("dim_org", ["stg_org", "stg_hr"]),
    ("fct_spend", ["stg_travel", "stg_card", "stg_expense", "dim_org"]),
    ("weekly_report", ["fct_spend", "dim_org"]),
]


def _checks(db, mapping, open_, clashes):
    out = []

    def check(asset, name, bad, detail):
        out.append({"asset": asset, "name": name, "passed": not bad, "detail": detail if bad else ""})

    def count(sql, *args):
        return db.execute(sql, args).fetchone()[0]

    for feed in data.FEEDS:
        asset = f"stg_{feed}"
        waiting = [k.split(".", 1)[1] for k in open_ + clashes if k.startswith(feed + ".")]
        missing = [t for t in data.TARGETS[feed] if t not in mapping[feed]]
        check(asset, "every field has one source column", waiting or missing,
              "waiting for a person: " + ", ".join(waiting) if waiting else "no column for " + ", ".join(missing))
    for asset, key in (("stg_travel", "booking_id"), ("stg_card", "txn_id"), ("stg_expense", "claim_id")):
        n = count(f"SELECT count(*) - count(DISTINCT {key}) FROM {asset}")
        check(asset, f"{key} is unique", n, f"{n} repeated")
        rows, total = data.STATED[asset[4:]]
        got_rows = count(f"SELECT count(*) FROM {asset}")
        got = count(f"SELECT round(coalesce(sum(amount), 0), 2) FROM {asset}")
        check(asset, "rows and total match the sender's", got_rows != rows or abs(got - total) > 0.005,
              f"sender says {rows} rows, {total:,.2f}; we hold {got_rows} rows, "
              + (f"{got:,.2f}" if "amount" in mapping[asset[4:]] else "no amount column yet"))
        n = count(f"SELECT count(*) FROM {asset} WHERE currency NOT IN (SELECT currency FROM fx)")
        check(asset, "currency is a known code", n, f"{n} rows with an unknown code")
    n = count("SELECT count(*) FROM stg_card c WHERE c.ticket != '' AND NOT EXISTS (SELECT 1 FROM "
              "stg_travel t WHERE t.booking_id = c.ticket AND t.spend_date = c.spend_date)")
    check("stg_card", "air charges match a booking on ticket and date", n, f"{n} charges match none")
    n = count("SELECT count(*) FROM stg_org o WHERE o.parent != '' AND o.parent NOT IN "
              "(SELECT cost_centre FROM stg_org)")
    check("dim_org", "every cost centre rolls up to the top", n, f"{n} with a missing parent")
    n = count("SELECT count(*) FROM stg_hr WHERE cost_centre IS NULL OR cost_centre NOT IN "
              "(SELECT cost_centre FROM stg_org)")
    check("dim_org", "every employee sits in a known cost centre", n, f"{n} employees do not")
    for asset in ("stg_travel", "stg_card", "stg_expense"):
        n = count(f"SELECT count(*) FROM {asset} WHERE employee_id IS NULL OR employee_id NOT IN "
                  "(SELECT employee_id FROM stg_hr)")
        check("fct_spend", f"{asset[4:]} rows belong to a known employee", n, f"{n} rows do not")
    return out


def monitor(delivery):
    if delivery not in data.DELIVERIES:
        raise Refused(f"delivery: pick one of {', '.join(data.DELIVERIES)}")
    out = []
    for feed in ("travel", "card", "expense"):
        usual = len(data.FEEDS[feed])
        history = [usual + d for d in (-3, 2, 0, -1, 4, 1, -2, 0, 3, -4, 1, 0, 2, -1)]
        rows, arrived, columns = usual, "05:10", list(data.FEEDS[feed][0])
        if delivery == "short" and feed == "travel":
            rows = usual // 2
        if delivery == "late" and feed == "card":
            arrived = "15:00"
        if delivery == "renamed" and feed == "expense":
            columns = ["Amount Claimed" if c == "Claimed Amount" else c for c in columns]
        median = statistics.median(history)
        alerts = []
        if abs(rows - median) > 0.3 * median:
            alerts.append(f"{rows} rows, the 14-day median is {median:g}")
        if arrived > "06:00":
            alerts.append(f"arrived {arrived} UTC, due by 06:00")
        gone = [c for c in data.FEEDS[feed][0] if c not in columns]
        if gone:
            alerts.append("agreed column missing: " + ", ".join(gone))
        out.append({"feed": feed, "name": data.FEED_NAMES[feed], "rows": rows, "arrived": arrived,
                    "history": history, "alerts": alerts})
    return out


def run(mapping=None, fixes=None, delivery="normal"):
    answers, fixes = mapping or {}, _fixes(fixes or {})
    mapping_, open_, clashes = _mapping(answers)
    watched = monitor(delivery)
    db = sqlite3.connect(":memory:")
    try:
        _load(db, mapping_, fixes)
        db.execute(DIM_ORG)
        db.execute(FCT_SPEND)
        checks = _checks(db, mapping_, open_, clashes)
        assets, state = [], {}
        for name, parents in ASSETS:
            failed = [c for c in checks if c["asset"] == name and not c["passed"]]
            blockers = [p for p in parents if state[p] != "built"]
            state[name] = "blocked" if blockers else "failed" if failed else "built"
            assets.append({"name": name, "after": parents, "state": state[name], "waits_for": blockers})
        ready = all(s == "built" for s in state.values())
        report, twice, org = None, [], []
        if ready:
            report = [{"unit": u, "category": c, "usd": v} for u, c, v in db.execute(REPORT)]
            twice = [{"claim": a, "charge": b, "employee": e, "amount": m, "currency": c}
                     for a, b, e, m, c in db.execute(PAID_TWICE)]
        if state["dim_org"] == "built":
            org = [p for (p,) in db.execute("SELECT path FROM dim_org ORDER BY path")]
    finally:
        db.close()
    alerts = [f"{w['name']}: {a}" for w in watched for a in w["alerts"]]
    return {
        "ready": ready, "open": len(open_), "assets": assets, "checks": checks, "report": report,
        "paid_twice": twice, "org": org, "monitor": watched, "alerts": alerts,
        "sent": "held" if alerts or not ready else "sent",
    }


def handover(mapping=None, fixes=None):
    result = run(mapping, fixes)
    if not result["ready"]:
        raise Refused("run: the handover is written only when every check passes")
    used, _, _ = _mapping(mapping or {})
    lines = [f"# {data.CUSTOMER}: data handover (made-up customer)", "", "## Data delivery",
             "Daily by 06:00 UTC. Travel, card and expense files carry a row count and total.", ""]
    for feed, columns in used.items():
        lines.append(f"### {data.FEED_NAMES[feed]}")
        lines += [f"- `{source}` -> {target}" for target, source in columns.items()]
        lines.append("")
    lines += ["## Decisions"]
    lines += [f"- {f['title']}: {f['choices'][(fixes or {})[f['id']]]}" for f in data.FIXES if f["id"] in (fixes or {})]
    lines += ["", "## Hierarchy mapping"] + [f"- {p}" for p in result["org"]]
    lines += ["", "## Scheduled reporting", "Spend by business unit and category in USD, Mondays 07:00.",
              "Rates used: " + ", ".join(f"{c} {r}" for c, r in data.RATES.items())]
    lines += ["", "## Pipeline monitoring",
              "A report is held when a file is over 30% off its 14-day median row count, arrives after "
              "06:00 UTC, or has lost an agreed column.", "", "## Checks at handover"]
    lines += [f"- {c['asset']}: {c['name']}" for c in result["checks"]]
    return "\n".join(lines) + "\n"
