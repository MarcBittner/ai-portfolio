"""Writes the creators and one vector per post into a SQLite file. Run when the image is built."""

import json
import sqlite3
import sys
from pathlib import Path

from . import embed, search
from .data import make

SCHEMA = """
create table creators (id integer primary key, handle text unique, followers int, fee int, adults int);
create table audience (creator_id int, country text, share int, primary key (creator_id, country));
create table creator_topics (creator_id int, topic text, primary key (creator_id, topic));
create table posts (id integer primary key, creator_id int, text text, flag text, days_ago int,
                    views int, likes int, vec blob);
create table paid_work (creator_id int, category text, months_ago int, views int, engagements int);
create table measure (method text primary key, result text);
create index posts_by_creator on posts (creator_id);
create index paid_by_creator on paid_work (creator_id);
"""


def build(path: Path | str, model: embed.Model | None, briefs: Path | str | None = None) -> None:
    path = Path(path)
    path.unlink(missing_ok=True)
    vectors: dict[str, bytes] = {}
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    post_id = 0
    for cid, c in enumerate(make(), 1):
        db.execute("insert into creators values (?,?,?,?,?)", (cid, c["handle"], c["followers"], c["fee"], c["adults"]))
        db.executemany("insert into audience values (?,?,?)", [(cid, k, v) for k, v in c["audience"].items()])
        db.executemany("insert into creator_topics values (?,?)", [(cid, t) for t in c["topics"]])
        for p in c["posts"]:
            post_id += 1
            if model and p["text"] not in vectors:
                vectors[p["text"]] = model.vector(p["text"]).tobytes()
            db.execute(
                "insert into posts values (?,?,?,?,?,?,?,?)",
                (post_id, cid, p["text"], p["flag"], p["days_ago"], p["views"], p["likes"], vectors.get(p["text"])),
            )
        db.executemany(
            "insert into paid_work values (?,?,?,?,?)",
            [(cid, w["category"], w["months_ago"], w["views"], w["engagements"]) for w in c["paid"]],
        )
    db.commit()
    db.close()
    if briefs:
        record_measure(path, model, json.loads(Path(briefs).read_text()))


def record_measure(path: Path, model: embed.Model | None, briefs: list[dict]) -> None:
    """Counts the 30 briefs once, for each way of ranking this database can do."""
    ways = [None] + ([model] if model else [])
    results = {(s := search.Store(path, model=way)).method: search.measure(s, briefs) for way in ways}
    db = sqlite3.connect(path)
    db.executemany("insert into measure values (?,?)", [(k, json.dumps(v)) for k, v in results.items()])
    db.commit()
    db.close()


if __name__ == "__main__":
    loaded = embed.load(sys.argv[2])
    if loaded is None:
        sys.exit("the embedding model did not load; the database needs its vectors")
    build(sys.argv[1], loaded, sys.argv[3])
