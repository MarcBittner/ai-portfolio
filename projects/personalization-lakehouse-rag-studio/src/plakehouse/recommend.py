"""Hybrid recommender over the gold tables: co-occurrence, tag affinity, popularity. Every result carries its reasons."""

import math
import sqlite3
from collections import defaultdict

WEIGHTS = {"collab": 0.5, "content": 0.35, "popularity": 0.15}


class Model:
    def __init__(self, db: sqlite3.Connection):
        self.title = dict(db.execute("SELECT id, title FROM items"))
        self.tags = defaultdict(list)
        for i, t in db.execute("SELECT item_id, tag FROM item_tags"):
            self.tags[i].append(t)
        self.pop = dict(db.execute("SELECT item_id, score FROM gold_popularity"))
        self.co = defaultdict(dict)
        for a, b, n in db.execute("SELECT a, b, n FROM gold_cooccur"):
            self.co[a][b] = n
        self.seen = defaultdict(dict)
        for u, i, w in db.execute("SELECT user_id, item_id, w FROM gold_member_item"):
            self.seen[u][i] = w
        self.aff = defaultdict(dict)
        for u, t, w in db.execute("SELECT user_id, tag, w FROM gold_member_tag"):
            self.aff[u][t] = w

    def recommend(self, user: str, k: int = 5, mode: str = "hybrid") -> dict:
        seen = self.seen.get(user, {})
        cands = [i for i in self.title if i not in seen]
        top_pop = max(self.pop.values(), default=1)
        pop = {i: self.pop.get(i, 0) / top_pop for i in cands}
        plain = mode == "popularity" or not seen
        collab: dict[str, float] = defaultdict(float)
        why_item: dict[str, tuple[float, str]] = {}
        for a, w in seen.items():
            for b, n in self.co.get(a, {}).items():
                if b in seen:
                    continue
                s = w * n / math.sqrt(max(self.pop.get(a, 1), 1) * max(self.pop.get(b, 1), 1))
                collab[b] += s
                if s > why_item.get(b, (0.0, ""))[0]:
                    why_item[b] = (s, a)
        content = {i: sum(self.aff.get(user, {}).get(t, 0) for t in self.tags[i]) for i in cands}

        def norm(d):
            m = max(d.values(), default=0) or 1
            return {i: d.get(i, 0) / m for i in cands}

        c1, c2 = norm(collab), norm(content)
        out = []
        for i in cands:
            score = pop[i] if plain else WEIGHTS["collab"] * c1[i] + WEIGHTS["content"] * c2[i] + WEIGHTS["popularity"] * pop[i]
            reasons = []
            if not plain:
                if i in why_item and c1[i] > 0.3:
                    reasons.append(f"members who engaged with “{self.title[why_item[i][1]]}” also engaged with this")
                tags = [t for t in self.tags[i] if self.aff.get(user, {}).get(t)]
                if tags and c2[i] > 0.3:
                    reasons.append("matches tags you engage with: " + ", ".join(tags))
            if not reasons:
                reasons.append("popular across all members" + (" (new member, no history yet)" if not seen else ""))
            out.append({"item_id": i, "title": self.title[i], "score": round(score, 3), "reasons": reasons})
        out.sort(key=lambda r: (-r["score"], r["item_id"]))
        return {"user": user, "mode": "popularity" if plain else mode, "cold_start": not seen, "history": len(seen), "items": out[:k]}


def evaluate(k: int = 5) -> dict:
    """Hold out each member's most recent event, rebuild every gold table from the rest, compare hit rate at k with a popularity baseline."""
    from plakehouse import data, lakehouse

    ok_items = {o["id"] for o in data.items()}
    rows = [r for r in data.events(1) + data.events(2)
            if r["user_id"] in {u["id"] for u in data.users()} and r["item_id"] in ok_items and r["action"] in data.ACTIONS]
    last: dict[str, dict] = {}
    for r in rows:
        if r["user_id"] not in last or r["ts"] >= last[r["user_id"]]["ts"]:
            last[r["user_id"]] = r
    held = {r["event_id"] for r in last.values()}
    db, _ = lakehouse.build_db([[dict(r, batch=1) for r in rows if r["event_id"] not in held]])
    model = Model(db)
    targets = {u: r["item_id"] for u, r in last.items() if r["item_id"] not in model.seen.get(u, {})}
    hit = {}
    for mode in ("popularity", "hybrid"):
        n = sum(1 for u, item in targets.items() if item in {x["item_id"] for x in model.recommend(u, k, mode)["items"]})
        hit[mode] = round(n / len(targets), 3)
    return {"k": k, "members": len(targets), "hit_rate": hit, "lift": round(hit["hybrid"] - hit["popularity"], 3)}
