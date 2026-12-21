"""MongoDB access. Real MongoDB when MONGO_URL is set, an in-process Mongo-compatible store otherwise."""

import os

from pymongo import MongoClient

_client = None


def backend() -> str:
    return "mongodb" if os.environ.get("MONGO_URL") else "mongomock (in-process, resets on restart)"


def db():
    global _client
    if _client is None:
        url = os.environ.get("MONGO_URL")
        if url:
            _client = MongoClient(url, serverSelectionTimeoutMS=3000)
        else:
            import mongomock

            _client = mongomock.MongoClient()
    return _client[os.environ.get("MONGO_DB", "reviewcycle")]


def reset_client() -> None:
    global _client
    _client = None
