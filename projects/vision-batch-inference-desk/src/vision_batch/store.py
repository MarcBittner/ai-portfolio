"""A small document store with Mongo-style filters, an upsert key and secondary indexes."""

from __future__ import annotations

from collections import defaultdict

OPS = {
    "$eq": lambda a, b: a == b,
    "$lt": lambda a, b: a is not None and a < b,
    "$lte": lambda a, b: a is not None and a <= b,
    "$gt": lambda a, b: a is not None and a > b,
    "$gte": lambda a, b: a is not None and a >= b,
    "$in": lambda a, b: a in b,
}
INDEXED = ("model", "condition", "camera", "labels")


class QueryError(ValueError):
    pass


def _matches(value, cond) -> bool:
    if isinstance(cond, dict):
        if "$elemMatch" in cond:
            return isinstance(value, list) and any(
                matches(item, cond["$elemMatch"]) for item in value
            )
        for op, arg in cond.items():
            if op not in OPS:
                raise QueryError(f"unsupported operator {op}")
            if not OPS[op](value, arg):
                return False
        return True
    if isinstance(value, list):
        return cond in value
    return value == cond


def matches(doc: dict, query: dict) -> bool:
    return all(_matches(doc.get(field), cond) for field, cond in query.items())


class ResultStore:
    def __init__(self) -> None:
        self.docs: dict[str, dict] = {}
        self.index: dict[str, dict[object, set[str]]] = {f: defaultdict(set) for f in INDEXED}
        self.duplicate_writes = 0

    @staticmethod
    def key(sample_id: int, model_key: str, digest: str) -> str:
        return f"{sample_id}:{model_key}:{digest}"

    def upsert(self, key: str, doc: dict) -> bool:
        if key in self.docs:
            self.duplicate_writes += 1
            return False
        self.docs[key] = doc
        for field in INDEXED:
            value = doc.get(field)
            for v in value if isinstance(value, list) else [value]:
                if v is not None:
                    self.index[field][v].add(key)
        return True

    def find(self, query: dict, limit: int = 24) -> dict:
        candidates: set[str] | None = None
        used = []
        for field, cond in query.items():
            if field in INDEXED and isinstance(cond, str):
                hit = self.index[field].get(cond, set())
                candidates = set(hit) if candidates is None else candidates & hit
                used.append(field)
        keys = self.docs.keys() if candidates is None else candidates
        examined = len(keys)
        found = sorted(
            (self.docs[k] for k in keys if matches(self.docs[k], query)),
            key=lambda d: d["sample_id"],
        )
        return {
            "matched": len(found),
            "examined": examined,
            "stored": len(self.docs),
            "indexes_used": used,
            "docs": found[:limit],
        }
