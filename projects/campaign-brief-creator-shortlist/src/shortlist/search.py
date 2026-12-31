"""Conditions decide in SQL who may be in; meaning only orders those who are left."""

import json
import os
import sqlite3
from pathlib import Path

import numpy as np

from . import embed, words
from .conditions import Conditions
from .data import in_words

DEFAULT_MODEL_DIR = os.path.expanduser("~/.cache/shortlist-model")

# The score is the mean of a creator's three closest posts, so one lucky post does not carry them.
QUERY = """
with eligible as (
  select c.id from creators c
  where (:country is null or exists (select 1 from audience a
           where a.creator_id = c.id and a.country = :country and a.share >= :min_share))
    and (:topic is null or exists (select 1 from creator_topics t
           where t.creator_id = c.id and t.topic = :topic))
    and (:max_fee is null or c.fee <= :max_fee)
    and c.adults >= :min_adults
    and (:rival is null or not exists (select 1 from paid_work w
           where w.creator_id = c.id and w.category = :rival and w.months_ago <= 6))
    and not exists (select 1 from posts x
           where x.creator_id = c.id and x.flag in (:leave0, :leave1, :leave2))
),
scored as (
  select p.creator_id, p.id as post_id, {score} as score,
         row_number() over (partition by p.creator_id order by {score} desc, p.id) as place
  from posts p join eligible e on e.id = p.creator_id
)
select creator_id, avg(score) as score, max(case when place = 1 then post_id end) as best_post
from scored where place <= 3
group by creator_id
order by score desc, creator_id
"""
BY_MEANING = QUERY.format(score="cosine_similarity(p.vec, :brief)")
BY_WORDS = QUERY.format(score="word_score(p.id)")


def _cosine(a: bytes, b: bytes) -> float:
    return float(np.dot(np.frombuffer(a, np.float32), np.frombuffer(b, np.float32)))


def money(value: int) -> str:
    return f"${value:,}"


def failing(c: dict, cond: Conditions) -> list[str]:
    """Every condition this creator does not meet, in plain words. Empty means they may be in."""
    why = []
    if cond.country:
        share = c["audience"].get(cond.country, 0)
        if cond.country not in c["audience"] or share < cond.min_share:
            where = in_words(cond.country)
            why.append(f"{share}% of followers are in {where}, you asked for at least {cond.min_share}%")
    if cond.topic and cond.topic not in c["topics"]:
        why.append(f"does not post about {cond.topic.lower()}")
    if cond.max_fee is not None and c["fee"] > cond.max_fee:
        why.append(f"fee {money(c['fee'])} is above your limit of {money(cond.max_fee)}")
    if c["adults"] < cond.min_adults:
        why.append(f"{c['adults']}% of followers are adults, you asked for at least {cond.min_adults}%")
    if cond.rival:
        recent = [w["months_ago"] for w in c["paid"] if w["category"] == cond.rival and w["months_ago"] <= 6]
        if recent:
            ago = min(recent)
            why.append(f"was paid to promote {cond.rival} {ago} month{'s' if ago > 1 else ''} ago")
    for flag in cond.leave_out:
        if any(p["flag"] == flag for p in c["posts"]):
            why.append(f"has a post about {flag}")
    return why


class Store:
    def __init__(self, path: Path | str, model: embed.Model | None | str = "load", model_dir: str | None = None):
        self.path = Path(path)
        if model == "load":
            model = embed.load(model_dir or os.environ.get("MODEL_DIR") or DEFAULT_MODEL_DIR)
        with self._connect() as db:
            have_vectors = db.execute("select count(*) from posts where vec is null").fetchone()[0] == 0
            self.model = model if have_vectors else None
            self._creators = self._load(db)
            self.index = words.Index(dict(db.execute("select id, text from posts")))
        self.by_id = {c["id"]: c for c in self._creators}
        self.posts = {p["id"]: p for c in self._creators for p in c["posts"]}

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(f"file:{self.path}?mode=ro&immutable=1", uri=True)
        db.row_factory = sqlite3.Row
        return db

    def _load(self, db: sqlite3.Connection) -> list[dict]:
        found = {r["id"]: dict(r) | {"audience": {}, "topics": [], "posts": [], "paid": []}
                 for r in db.execute("select * from creators order by id")}
        for r in db.execute("select * from audience"):
            found[r["creator_id"]]["audience"][r["country"]] = r["share"]
        for r in db.execute("select * from creator_topics"):
            found[r["creator_id"]]["topics"].append(r["topic"])
        for r in db.execute("select id, creator_id, text, flag, days_ago, views, likes from posts order by id"):
            found[r["creator_id"]]["posts"].append(dict(r))
        for r in db.execute("select * from paid_work order by months_ago"):
            found[r["creator_id"]]["paid"].append(dict(r))
        return list(found.values())

    def creators(self) -> list[dict]:
        return self._creators

    def measured(self) -> dict | None:
        db = self._connect()
        try:
            row = db.execute("select result from measure where method = ?", (self.method,)).fetchone()
        finally:
            db.close()
        return json.loads(row["result"]) if row else None

    @property
    def method(self) -> str:
        return "meaning" if self.model else "words"

    def ranked(self, cond: Conditions, limit: int | None = 10) -> list[sqlite3.Row]:
        params = {
            "country": cond.country, "min_share": cond.min_share, "topic": cond.topic, "max_fee": cond.max_fee,
            "min_adults": cond.min_adults, "rival": cond.rival,
        }
        for i in range(3):
            params[f"leave{i}"] = cond.leave_out[i] if i < len(cond.leave_out) else None
        query = cond.looking_for.strip() or (cond.topic or "")
        db = self._connect()
        try:
            if self.model:
                params["brief"] = self.model.vector(query).tobytes()
                db.create_function("cosine_similarity", 2, _cosine, deterministic=True)
                sql = BY_MEANING
            else:
                scores = self.index.scores(query)
                db.create_function("word_score", 1, scores.__getitem__, deterministic=True)
                sql = BY_WORDS
            rows = db.execute(sql, params).fetchall()
        finally:
            db.close()
        return rows if limit is None else rows[:limit]

    def _row(self, place: int, ranked: sqlite3.Row, cond: Conditions) -> dict:
        c = self.by_id[ranked["creator_id"]]
        post = self.posts[ranked["best_post"]]
        views = sorted(p["views"] for p in c["posts"])
        typical = int((views[(len(views) - 1) // 2] + views[len(views) // 2]) / 2)
        paid = c["paid"]
        seen = sum(w["views"] for w in paid)
        rate = round(100 * sum(w["engagements"] for w in paid) / seen, 1) if seen else None
        share = c["audience"].get(cond.country, 0) if cond.country else None

        facts = []
        if cond.country:
            facts.append(f"{share}% of followers are in {in_words(cond.country)}")
        limit = f" (your limit {money(cond.max_fee)})" if cond.max_fee is not None else ""
        facts.append(f"one post costs {money(c['fee'])}{limit}")
        if paid:
            many = "s" if len(paid) > 1 else ""
            facts.append(f"{len(paid)} earlier paid post{many} got {rate}% likes and comments per view")
        else:
            facts.append("there is no earlier paid work to judge by")
        closest = "meaning" if self.model else "wording"
        reason = f"Passes every condition and ranks {place} on the {closest} of their posts: " + ", ".join(facts) + "."
        return {
            "place": place, "handle": c["handle"], "followers": c["followers"], "fee": c["fee"],
            "adults": c["adults"], "share": share, "typical_views": typical, "paid_count": len(paid),
            "paid_rate": rate, "closeness": round(100 * max(0.0, ranked["score"])) if self.model else None,
            "reason": reason,
            "post": {key: post[key] for key in ("text", "days_ago", "views", "likes")},
        }

    def left_out(self, cond: Conditions) -> dict | None:
        """The creator with the most followers, among those on the topic, whom a condition put out."""
        pool = [c for c in self._creators if not cond.topic or cond.topic in c["topics"]] or self._creators
        out = [(c, failing(c, cond)) for c in pool]
        out = [(c, why) for c, why in out if why]
        if not out:
            return None
        c, why = max(out, key=lambda pair: pair[0]["followers"])
        return {"handle": c["handle"], "followers": c["followers"], "why": why}

    def find(self, cond: Conditions, previous: Conditions | None = None) -> dict:
        every = self.ranked(cond, limit=None)
        ten = [self._row(i, r, cond) for i, r in enumerate(every[:10], 1)]
        result = {
            "ranked_by": self.method, "total": len(self._creators), "passed": len(every), "ten": ten,
            "left_out": self.left_out(cond), "changes": None,
        }
        if previous is not None:
            result["changes"] = self._changes(previous, cond, every)
        return result

    def _changes(self, previous: Conditions, cond: Conditions, every: list) -> dict:
        before = self.ranked(previous, limit=None)
        old = {r["creator_id"]: i for i, r in enumerate(before, 1)}
        new = {r["creator_id"]: i for i, r in enumerate(every, 1)}
        old_ten = [r["creator_id"] for r in before[:10]]
        new_ten = [r["creator_id"] for r in every[:10]]
        came = []
        for cid in new_ten:
            if cid in old_ten:
                continue
            was = failing(self.by_id[cid], previous)
            if was:
                why = "Before, they were out: " + "; ".join(was) + "."
            else:
                why = f"Moved up from place {old[cid]} to {new[cid]}."
            came.append({"handle": self.by_id[cid]["handle"], "why": why})
        went = []
        for cid in old_ten:
            if cid in new_ten:
                continue
            now = failing(self.by_id[cid], cond)
            if now:
                why = "Now out: " + "; ".join(now) + "."
            else:
                why = f"Now place {new[cid]}, behind creators whose posts are closer."
            went.append({"handle": self.by_id[cid]["handle"], "why": why})
        return {"came_in": came, "went_out": went}


def measure(store: Store, briefs: list[dict]) -> dict:
    """How many of the ten fit, for this ranking and for sorting the same eligible creators by followers."""
    from . import reader

    totals = {"ranked": 0, "followers": 0, "possible": 0}
    for item in briefs:
        looking = reader.by_rules(item["brief"]).looking_for
        cond = Conditions(**item["conditions"], looking_for=looking)
        fitting = set(item["fitting"])
        every = [store.by_id[r["creator_id"]] for r in store.ranked(cond, limit=None)]
        by_followers = sorted(every, key=lambda c: (-c["followers"], c["id"]))
        totals["ranked"] += sum(c["handle"] in fitting for c in every[:10])
        totals["followers"] += sum(c["handle"] in fitting for c in by_followers[:10])
        totals["possible"] += min(10, len(fitting))
    n = len(briefs)
    return {
        "briefs": n, "meaning": round(totals["ranked"] / n, 1), "followers": round(totals["followers"] / n, 1),
        "possible": round(totals["possible"] / n, 1),
    }
