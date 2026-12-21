import json

from . import db, feeds
from .normalize import Reject, normalize


def run(store: db.Store, feed: str) -> dict:
    rows = feeds.raw_rows(feed)
    c = {
        "feed": feed,
        "read": len(rows),
        "inserted": 0,
        "updated": 0,
        "unchanged": 0,
        "stale": 0,
        "rejected": 0,
    }
    rejects = []
    with store.lock:
        conn = store.conn
        for r in rows:
            try:
                n = normalize(feed, r)
            except (Reject, KeyError, ValueError) as e:
                code, detail = (e.code, e.detail) if isinstance(e, Reject) else ("bad_row", str(e))
                rejects.append(
                    (
                        feed,
                        r["_line"],
                        code,
                        detail,
                        json.dumps({k: v for k, v in r.items() if k != "_line"}),
                    )
                )
                c["rejected"] += 1
                continue
            h = db.row_hash(n)
            cur = conn.execute(
                "SELECT as_of, row_hash FROM units WHERE property=? AND unit=?",
                (n["property"], n["unit"]),
            ).fetchone()
            if cur is None:
                c["inserted"] += 1
            elif cur["row_hash"] == h:
                c["unchanged"] += 1
                continue
            elif cur["as_of"] > n["as_of"]:
                c["stale"] += 1
                continue
            else:
                c["updated"] += 1
            conn.execute(
                "INSERT OR REPLACE INTO units VALUES (?,?,?,?,?,?,?,?)",
                (
                    n["property"],
                    n["unit"],
                    n["bedrooms"],
                    n["rent_cents"],
                    n["status"],
                    n["as_of"],
                    feed,
                    h,
                ),
            )
        cur = conn.execute(
            "INSERT INTO runs (feed, read, inserted, updated, unchanged, stale, rejected) VALUES (?,?,?,?,?,?,?)",
            (
                feed,
                c["read"],
                c["inserted"],
                c["updated"],
                c["unchanged"],
                c["stale"],
                c["rejected"],
            ),
        )
        c["run_id"] = cur.lastrowid
        conn.executemany(
            "INSERT INTO rejects (run_id, feed, line, code, detail, raw) VALUES (?,?,?,?,?,?)",
            [(c["run_id"], *x) for x in rejects],
        )
        conn.commit()
    return c
