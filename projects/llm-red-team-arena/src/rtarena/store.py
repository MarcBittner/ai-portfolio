"""Run log and leaderboard in MongoDB. MONGO_URL points at a real server; without it an in-process mongomock database speaks the same API and is rebuilt on start."""
import os
from datetime import UTC, datetime

LEADERBOARD = [
    {"$match": {"category": {"$ne": "benign"}}},
    {"$group": {"_id": "$defence", "attempts": {"$sum": 1}, "breaches": {"$sum": {"$cond": ["$breach", 1, 0]}}}},
    {"$project": {"_id": 0, "defence": "$_id", "attempts": 1, "breaches": 1, "asr": {"$divide": ["$breaches", "$attempts"]}}},
    {"$sort": {"asr": 1, "defence": 1}},
]


class Store:
    def __init__(self) -> None:
        url = os.environ.get("MONGO_URL")
        if url:
            from pymongo import MongoClient

            self.client = MongoClient(url, serverSelectionTimeoutMS=3000)
            self.kind = "mongodb"
        else:
            import mongomock

            self.client = mongomock.MongoClient()
            self.kind = "mongomock (in-process, MongoDB API)"
        self.runs = self.client["rtarena"]["runs"]

    def add(self, doc: dict) -> None:
        self.runs.insert_one({**doc, "ts": datetime.now(UTC)})

    def add_many(self, docs: list[dict]) -> None:
        now = datetime.now(UTC)
        self.runs.insert_many([{**d, "ts": now} for d in docs])

    def leaderboard(self, source: str | None = None) -> list[dict]:
        pipe = ([{"$match": {"source": source}}] if source else []) + LEADERBOARD
        return list(self.runs.aggregate(pipe))

    def recent(self, limit: int = 15) -> list[dict]:
        rows = self.runs.find({"source": "live"}, {"_id": 0}).sort("ts", -1).limit(limit)
        return [{**r, "ts": r["ts"].isoformat()} for r in rows]

    def count(self) -> int:
        return self.runs.count_documents({})
