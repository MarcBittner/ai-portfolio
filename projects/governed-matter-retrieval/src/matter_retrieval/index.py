import json
import re
import sqlite3
import threading
from collections import Counter
from functools import cache
from pathlib import Path

import numpy as np

from . import access, contract, graph
from .chunking import STRATEGIES, chunk
from .embed import embed
from .redact import redact

DATA = Path(__file__).parent / "data"
SNAPSHOTS = ["before_delivery", "after_delivery"]
MODES = ["bm25", "vector", "hybrid", "hybrid_graph"]
STOP = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "does", "for", "from", "had", "has",
    "have", "how", "in", "is", "it", "of", "on", "or", "our", "the", "to", "was", "we", "were", "what",
    "when", "which", "who", "why", "with", "still", "any",
})


def matter() -> dict:
    return json.loads((DATA / "matter.json").read_text())


class Index:
    def __init__(self, snapshot: str, strategy: str):
        self.snapshot, self.strategy = snapshot, strategy
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self.quarantine: list[dict] = []
        self.redactions: dict[str, list[str]] = {}
        self._build()

    def _build(self):
        source = matter()
        documents = source["documents"] + (
            source["late_delivery"] if self.snapshot == "after_delivery" else []
        )
        self.db.executescript(
            "CREATE TABLE documents(doc_id TEXT PRIMARY KEY, matter_id, source_system, custodian, doc_type,"
            " dated, privilege, confidentiality, title, body, sha256, superseded_by);"
            "CREATE TABLE chunks(id INTEGER PRIMARY KEY, doc_id, ordinal, text);"
            "CREATE VIRTUAL TABLE chunks_fts USING fts5(text, tokenize='porter unicode61');"
            "CREATE TABLE mentions(entity, doc_id, UNIQUE(entity, doc_id));"
        )
        rules, seen, supersedes = contract.load("document"), {}, []
        for doc in documents:
            problems = contract.violations(doc, rules, seen)
            if problems:
                self.quarantine.append(
                    {"doc_id": doc.get("doc_id"), "title": doc.get("title"), "reasons": problems}
                )
                continue
            sha = contract.content_hash(doc["body"])
            seen[sha] = doc["doc_id"]
            body, found = redact(doc["body"])
            if found:
                self.redactions[doc["doc_id"]] = found
            self.db.execute(
                "INSERT INTO documents VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL)",
                [doc[k] for k in rules["required"][:-1]] + [body, sha],
            )
            if doc.get("supersedes"):
                supersedes.append((doc["doc_id"], doc["supersedes"]))
            for n, text in enumerate(chunk(body, self.strategy)):
                row = self.db.execute(
                    "INSERT INTO chunks(doc_id, ordinal, text) VALUES(?,?,?)", (doc["doc_id"], n, text)
                )
                self.db.execute(
                    "INSERT INTO chunks_fts(rowid, text) VALUES(?,?)",
                    (row.lastrowid, f"{doc['title']}. {text}"),
                )
            for name in graph.entities(f"{doc['title']} {body} {doc['custodian']}"):
                self.db.execute("INSERT OR IGNORE INTO mentions VALUES(?,?)", (name, doc["doc_id"]))
        for new, old in supersedes:
            self.db.execute("UPDATE documents SET superseded_by=? WHERE doc_id=?", (new, old))
        rows = self.db.execute(
            "SELECT c.id, d.title || '. ' || c.text AS t FROM chunks c JOIN documents d USING(doc_id) ORDER BY c.id"
        ).fetchall()
        self.row_of = {r["id"]: i for i, r in enumerate(rows)}
        self.vectors = embed([r["t"] for r in rows])

    def documents(self) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute("SELECT * FROM documents ORDER BY doc_id")]

    def chunk_texts(self) -> list[str]:
        with self.lock:
            return [r["text"] for r in self.db.execute("SELECT text FROM chunks")]

    def _allowed(self, role: str, include_superseded: bool) -> dict[int, sqlite3.Row]:
        clause, params = access.where(role)
        if not include_superseded:
            clause += " AND d.superseded_by IS NULL"
        sql = f"SELECT c.id, c.doc_id, c.ordinal, c.text FROM chunks c JOIN documents d USING(doc_id) WHERE {clause}"
        return {r["id"]: r for r in self.db.execute(sql, params)}

    def _bm25(self, query: str, allowed: dict) -> list[int]:
        terms = [t for t in re.findall(r"[A-Za-z0-9]+", query.lower()) if t not in STOP]
        if not terms:
            return []
        rows = self.db.execute(
            "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH ? ORDER BY bm25(chunks_fts), rowid",
            (" OR ".join(f'"{t}"' for t in terms),),
        )
        return [r["rowid"] for r in rows if r["rowid"] in allowed]

    def _vector(self, query_vector: np.ndarray, allowed: dict) -> list[int]:
        ids = list(allowed)
        if not ids:
            return []
        scores = self.vectors[[self.row_of[i] for i in ids]] @ query_vector
        return [ids[i] for i in np.argsort(-scores, kind="stable")]

    def _graph(self, query: str, allowed: dict, ranked: list[int]) -> tuple[list[int], list[str]]:
        names = graph.entities(query)
        docs = {allowed[i]["doc_id"] for i in allowed}
        # Links are followed only through documents this role may read.
        by_doc: dict[str, set[str]] = {}
        for r in self.db.execute("SELECT entity, doc_id FROM mentions"):
            if r["doc_id"] in docs:
                by_doc.setdefault(r["doc_id"], set()).add(r["entity"])
        count = Counter(e for found in by_doc.values() for e in found)
        # One hop: parts and records that a named entity's readable documents also mention.
        shared = Counter(
            e for found in by_doc.values() if found & names for e in found - names
            if graph.kind(e) in ("part", "record")
        )
        named_docs = sum(bool(found & names) for found in by_doc.values())
        weight = {e: 1 / count[e] for e in names if e in count}
        weight |= {e: 0.5 * n / named_docs / count[e] for e, n in shared.items()}
        score = {d: sum(weight.get(e, 0) for e in found) for d, found in by_doc.items()}
        score = {d: v for d, v in score.items() if v} if names else {}
        order = {i: n for n, i in enumerate(ranked)}
        hits = [i for i in allowed if allowed[i]["doc_id"] in score]
        hits.sort(key=lambda i: (-score[allowed[i]["doc_id"]], order.get(i, len(order)), i))
        return hits, sorted(names)

    def search(self, query: str, role: str, mode: str = "hybrid_graph", k: int = 5,
               include_superseded: bool = False) -> dict:
        query_vector = embed([query])[0]
        with self.lock:
            allowed = self._allowed(role, include_superseded)
            lists = {}
            if mode != "vector":
                lists["bm25"] = self._bm25(query, allowed)
            if mode != "bm25":
                lists["vector"] = self._vector(query_vector, allowed)
            linked: list[str] = []
            if mode == "hybrid_graph":
                hits, linked = self._graph(query, allowed, lists["vector"])
                if hits:
                    lists["graph"] = hits
            fused: dict[int, float] = {}
            for ids in lists.values():
                for rank, cid in enumerate(ids, 1):
                    fused[cid] = fused.get(cid, 0.0) + 1.0 / (60 + rank)
            passages, used = [], set()
            for cid in sorted(fused, key=lambda i: (-fused[i], i)):
                doc_id = allowed[cid]["doc_id"]
                if doc_id in used:
                    continue
                used.add(doc_id)
                doc = dict(self.db.execute("SELECT * FROM documents WHERE doc_id=?", (doc_id,)).fetchone())
                del doc["body"]
                passages.append(
                    doc
                    | {
                        "chunk": allowed[cid]["ordinal"],
                        "text": allowed[cid]["text"],
                        "ranks": {n: ids.index(cid) + 1 for n, ids in lists.items() if cid in ids},
                        "stale": self.snapshot == "before_delivery" and doc["source_system"] == "file-share",
                    }
                )
                if len(passages) == k:
                    break
            readable = len({r["doc_id"] for r in allowed.values()})
            total = self.db.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        return {"passages": passages, "entities": linked, "readable": readable, "withheld": total - readable}

    def facts(self, role: str, names: list[str]) -> list[dict]:
        clause, params = access.where(role)
        with self.lock:
            out = []
            for name in names:
                rows = self.db.execute(
                    "SELECT m.doc_id FROM mentions m JOIN documents d USING(doc_id)"
                    f" WHERE m.entity=? AND d.superseded_by IS NULL AND {clause} ORDER BY m.doc_id",
                    [name, *params],
                )
                out.append({"entity": name, "kind": graph.kind(name), "documents": [r[0] for r in rows]})
        return out


@cache
def index(snapshot: str = "before_delivery", strategy: str = "paragraph") -> Index:
    if snapshot not in SNAPSHOTS or strategy not in STRATEGIES:
        raise ValueError("unknown snapshot or chunking strategy")
    return Index(snapshot, strategy)
