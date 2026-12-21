"""Bronze / silver / gold layers in SQLite. Gold tables are plain SQL over silver, so every recommendation traces back to events."""

import sqlite3

from plakehouse import data

W = "CASE action WHEN 'view' THEN 1 WHEN 'save' THEN 2 WHEN 'apply' THEN 3 END"

RULES = [
    ("missing_user", "user_id IS NULL"),
    ("unknown_user", "user_id NOT IN (SELECT id FROM users)"),
    ("unknown_item", "item_id NOT IN (SELECT id FROM items)"),
    ("bad_action", "action NOT IN ('view','save','apply')"),
]

GOLD = {
    "gold_popularity": f"SELECT item_id, SUM({W}) AS score FROM silver_events GROUP BY item_id",
    "gold_member_item": f"SELECT user_id, item_id, SUM({W}) AS w, MAX(ts) AS last_ts FROM silver_events GROUP BY user_id, item_id",
    "gold_cooccur": "SELECT a.item_id AS a, b.item_id AS b, COUNT(*) AS n FROM gold_member_item a "
                    "JOIN gold_member_item b ON a.user_id = b.user_id AND a.item_id <> b.item_id GROUP BY a.item_id, b.item_id",
    "gold_member_tag": "SELECT m.user_id, t.tag, SUM(m.w) AS w FROM gold_member_item m JOIN item_tags t ON t.item_id = m.item_id GROUP BY m.user_id, t.tag",
}


def build_db(batches: list[list[dict]]) -> tuple[sqlite3.Connection, dict]:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.executescript("CREATE TABLE users(id TEXT); CREATE TABLE items(id TEXT, title TEXT, kind TEXT, text TEXT); CREATE TABLE item_tags(item_id TEXT, tag TEXT);"
                     "CREATE TABLE bronze_events(event_id TEXT, user_id TEXT, item_id TEXT, action TEXT, ts INT, batch INT);"
                     "CREATE TABLE silver_events(event_id TEXT PRIMARY KEY, user_id TEXT, item_id TEXT, action TEXT, ts INT, batch INT);"
                     "CREATE TABLE quarantine(event_id TEXT, rule TEXT, batch INT);")
    db.executemany("INSERT INTO users VALUES (?)", [(u["id"],) for u in data.users()])
    its = data.items()
    db.executemany("INSERT INTO items VALUES (?,?,?,?)", [(o["id"], o["title"], o["kind"], o["text"]) for o in its])
    db.executemany("INSERT INTO item_tags VALUES (?,?)", [(o["id"], t) for o in its for t in o["tags"]])
    report: dict = {"batches": []}
    for n, rows in enumerate(batches, 1):
        before = db.execute("SELECT COUNT(*) FROM silver_events").fetchone()[0]
        db.execute("DELETE FROM bronze_events")
        db.executemany("INSERT INTO bronze_events VALUES (:event_id,:user_id,:item_id,:action,:ts,:batch)", rows)
        failed: set[str] = set()
        for name, cond in RULES:
            ids = [r[0] for r in db.execute(f"SELECT event_id FROM bronze_events WHERE ({cond})") if r[0] not in failed]
            db.executemany("INSERT INTO quarantine VALUES (?,?,?)", [(i, name, n) for i in ids])
            failed.update(ids)
        db.execute("INSERT OR IGNORE INTO silver_events SELECT * FROM bronze_events WHERE event_id NOT IN (SELECT event_id FROM quarantine)")
        added = db.execute("SELECT COUNT(*) FROM silver_events").fetchone()[0] - before
        rules = dict(db.execute("SELECT rule, COUNT(*) FROM quarantine WHERE batch = ? GROUP BY rule", (n,)).fetchall())
        report["batches"].append({"batch": n, "bronze_rows": len(rows), "quarantined": len(failed),
                                  "duplicates_merged": len(rows) - len(failed) - added, "silver_added": added, "failed_rules": rules})
    for name, sql in GOLD.items():
        db.execute(f"CREATE TABLE {name} AS {sql}")
    report["tables"] = {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                        for t in ("silver_events", "quarantine", "gold_popularity", "gold_member_item", "gold_cooccur", "gold_member_tag")}
    report["through_batch"] = len(batches)
    return db, report


def build(n_batches: int = 2) -> tuple[sqlite3.Connection, dict]:
    return build_db([data.events(b) for b in range(1, max(1, min(n_batches, 2)) + 1)])


QUESTIONS = [
    {"ask": "Which opportunities are most popular?", "match": ("popular", "top", "most"),
     "sql": "SELECT i.title, p.score FROM gold_popularity p JOIN items i ON i.id = p.item_id ORDER BY p.score DESC, i.id LIMIT 5"},
    {"ask": "How many events fell into quarantine, by rule?", "match": ("quarantine", "rejected", "broken"),
     "sql": "SELECT rule, COUNT(*) AS events FROM quarantine GROUP BY rule ORDER BY events DESC, rule"},
    {"ask": "Which tags do members engage with most?", "match": ("tag", "topic", "engage"),
     "sql": "SELECT tag, SUM(w) AS weight FROM gold_member_tag GROUP BY tag ORDER BY weight DESC, tag"},
    {"ask": "How many members and events are in the silver layer?", "match": ("how many", "count", "members"),
     "sql": "SELECT COUNT(DISTINCT user_id) AS members, COUNT(*) AS events FROM silver_events"},
]


def ask(db: sqlite3.Connection, q: str) -> dict:
    low = q.lower()
    for item in QUESTIONS:
        if item["ask"].lower() == low or any(m in low for m in item["match"]):
            cur = db.execute(item["sql"])
            return {"answered": True, "question": item["ask"], "sql": item["sql"], "columns": [c[0] for c in cur.description], "rows": cur.fetchall()}
    return {"answered": False, "reason": "No reviewed SQL question matches. The desk only runs the reviewed read-only statements."}
