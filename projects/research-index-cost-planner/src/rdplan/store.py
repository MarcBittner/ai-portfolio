import json
import math
import re
import sqlite3
import threading
from collections import Counter, defaultdict
from dataclasses import dataclass, field

STOP = {"a", "an", "the", "of", "for", "and", "or", "in", "on", "to", "we", "that", "with", "across"}
TOKEN = re.compile(r"[a-z0-9][a-z0-9-]*")
KINDS = ("paper", "patent")
K1, B = 1.5, 0.75

ROW_UNIT, POSTING_UNIT, FETCH_UNIT = 1.0, 0.1, 1.0
USD_PER_MILLION_UNITS = 0.40


class IndexUnavailable(RuntimeError):
    pass


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


def validate(rec: object) -> tuple[dict | None, list[str]]:
    if not isinstance(rec, dict):
        return None, ["record is not an object"]
    problems = []
    for name in ("id", "org", "title", "abstract"):
        v = rec.get(name)
        if not isinstance(v, str) or not v.strip():
            problems.append(f"{name} missing or empty")
    if rec.get("kind") not in KINDS:
        problems.append(f"kind must be one of {', '.join(KINDS)}")
    year = rec.get("year")
    if isinstance(year, bool) or not isinstance(year, int) or not 1900 <= year <= 2027:
        problems.append("year must be an integer 1900-2027")
    cites = rec.get("cites", 0)
    if isinstance(cites, bool) or not isinstance(cites, int) or cites < 0:
        problems.append("cites must be a non-negative integer")
    if problems:
        return None, problems
    return {
        "id": rec["id"].strip(), "kind": rec["kind"], "year": year, "org": rec["org"].strip(),
        "field": str(rec.get("field") or "unclassified"), "title": rec["title"].strip(),
        "abstract": rec["abstract"].strip(), "cites": cites,
    }, []


@dataclass
class Filters:
    kind: str | None = None
    year_from: int | None = None
    org: str | None = None

    def sql(self) -> tuple[str, list]:
        parts, args = [], []
        if self.kind:
            parts.append("kind = ?")
            args.append(self.kind)
        if self.year_from:
            parts.append("year >= ?")
            args.append(self.year_from)
        if self.org:
            parts.append("org = ?")
            args.append(self.org)
        return (" WHERE " + " AND ".join(parts)) if parts else "", args

    @property
    def active(self) -> bool:
        return bool(self.kind or self.year_from or self.org)


@dataclass
class Result:
    ids: list[str]
    units: float
    detail: dict = field(default_factory=dict)


class Store:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            """
            CREATE TABLE docs (id TEXT PRIMARY KEY, kind TEXT, year INTEGER, org TEXT, field TEXT,
                               title TEXT, abstract TEXT, cites INTEGER);
            CREATE INDEX idx_kind_year ON docs(kind, year);
            CREATE INDEX idx_org ON docs(org);
            CREATE TABLE quarantine (seq INTEGER PRIMARY KEY AUTOINCREMENT, batch INTEGER, raw TEXT, reasons TEXT);
            """
        )
        self.postings: dict[str, dict[str, int]] = defaultdict(dict)
        self.doc_terms: dict[str, Counter] = {}
        self.total_len = 0
        self.batches = 0
        self.search_up = True

    def __len__(self) -> int:
        return len(self.doc_terms)

    def _unindex(self, doc_id: str) -> None:
        terms = self.doc_terms.pop(doc_id, None)
        if terms is None:
            return
        self.total_len -= sum(terms.values())
        for t in terms:
            self.postings[t].pop(doc_id, None)
            if not self.postings[t]:
                del self.postings[t]

    def ingest(self, records: list) -> dict:
        accepted = updated = 0
        quarantined = []
        with self.lock:
            self.batches += 1
            for raw in records:
                rec, problems = validate(raw)
                if rec is None:
                    reasons = "; ".join(problems)
                    self.db.execute("INSERT INTO quarantine(batch, raw, reasons) VALUES (?,?,?)",
                                    (self.batches, json.dumps(raw, default=str)[:300], reasons))
                    quarantined.append({"id": raw.get("id") if isinstance(raw, dict) else None, "reasons": problems})
                    continue
                existed = rec["id"] in self.doc_terms
                self.db.execute(
                    "INSERT INTO docs VALUES (:id,:kind,:year,:org,:field,:title,:abstract,:cites) "
                    "ON CONFLICT(id) DO UPDATE SET kind=:kind, year=:year, org=:org, field=:field, "
                    "title=:title, abstract=:abstract, cites=:cites", rec)
                self._unindex(rec["id"])
                terms = Counter(tokenize(rec["title"] + " " + rec["abstract"]))
                self.doc_terms[rec["id"]] = terms
                self.total_len += sum(terms.values())
                for t, tf in terms.items():
                    self.postings[t][rec["id"]] = tf
                updated += existed
                accepted += not existed
            self.db.commit()
        return {"batch": self.batches, "received": len(records), "accepted": accepted, "updated": updated,
                "quarantined": len(quarantined), "quarantine_detail": quarantined, "total_docs": len(self)}

    def quarantine(self, limit: int = 20) -> list[dict]:
        with self.lock:
            rows = self.db.execute("SELECT seq, batch, raw, reasons FROM quarantine ORDER BY seq DESC LIMIT ?", (limit,))
            return [dict(r) for r in rows]

    def quarantine_count(self) -> int:
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM quarantine").fetchone()[0]

    def _filter_ids(self, f: Filters) -> list[str]:
        where, args = f.sql()
        return [r[0] for r in self.db.execute("SELECT id FROM docs" + where, args)]

    def _bm25(self, terms: list[str], allowed: set[str] | None, limit: int) -> tuple[list[str], int]:
        n = len(self.doc_terms)
        avg = self.total_len / n if n else 1.0
        scores: dict[str, float] = defaultdict(float)
        reads = 0
        for t in set(terms):
            plist = self.postings.get(t)
            if not plist:
                continue
            idf = math.log(1 + (n - len(plist) + 0.5) / (len(plist) + 0.5))
            if allowed is not None and len(allowed) < len(plist):
                pairs = [(d, plist[d]) for d in allowed if d in plist]
                reads += len(allowed)
            else:
                pairs = [(d, tf) for d, tf in plist.items() if allowed is None or d in allowed]
                reads += len(plist)
            for d, tf in pairs:
                dl = sum(self.doc_terms[d].values())
                scores[d] += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * dl / avg))
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
        return [d for d, _ in ranked[:limit]], reads

    def relational(self, terms: list[str], f: Filters, limit: int) -> Result:
        where, args = f.sql()
        with self.lock:
            rows = self.db.execute("SELECT id, title, abstract, cites FROM docs" + where, args).fetchall()
        need = set(terms)
        hits = [(r["cites"], r["id"]) for r in rows if need <= set(tokenize(r["title"] + " " + r["abstract"]))]
        hits.sort(key=lambda h: (-h[0], h[1]))
        return Result([i for _, i in hits[:limit]], len(rows) * ROW_UNIT + len(hits[:limit]) * FETCH_UNIT,
                      {"rows_examined": len(rows), "matched": len(hits), "ordering": "citations"})

    def search(self, terms: list[str], f: Filters, limit: int) -> Result:
        if not self.search_up:
            raise IndexUnavailable("search index is not answering")
        with self.lock:
            over = limit * 3 if f.active else limit
            top, reads = self._bm25(terms, None, over)
            kept = top
            if f.active:
                ok = set(self._filter_ids(f)) if len(top) else set()
                kept = [d for d in top if d in ok]
        return Result(kept[:limit], reads * POSTING_UNIT + len(kept[:limit]) * FETCH_UNIT,
                      {"postings_read": reads, "ordering": "bm25", "filter": f"after ranking (top {over} only)"})

    def hybrid(self, terms: list[str], f: Filters, limit: int) -> Result:
        if not self.search_up:
            raise IndexUnavailable("search index is not answering")
        with self.lock:
            allowed = set(self._filter_ids(f)) if f.active else None
            top, reads = self._bm25(terms, allowed, limit)
        id_cost = (len(allowed) * 0.02) if allowed is not None else 0.0
        return Result(top, reads * POSTING_UNIT + id_cost + len(top) * FETCH_UNIT,
                      {"postings_read": reads, "ids_from_relational": len(allowed) if allowed is not None else None,
                       "ordering": "bm25", "filter": "before ranking (exact)"})

    def fetch(self, ids: list[str]) -> list[dict]:
        if not ids:
            return []
        with self.lock:
            q = ",".join("?" * len(ids))
            rows = {r["id"]: dict(r) for r in self.db.execute(f"SELECT * FROM docs WHERE id IN ({q})", ids)}
        return [rows[i] for i in ids if i in rows]

    def stats(self) -> dict:
        with self.lock:
            by_kind = {r[0]: r[1] for r in self.db.execute("SELECT kind, COUNT(*) FROM docs GROUP BY kind")}
            years = self.db.execute("SELECT MIN(year), MAX(year) FROM docs").fetchone()
            orgs = [r[0] for r in self.db.execute("SELECT DISTINCT org FROM docs ORDER BY org")]
        return {"docs": len(self), "by_kind": by_kind, "years": [years[0], years[1]], "terms_indexed": len(self.postings),
                "orgs": orgs, "quarantined": self.quarantine_count(), "search_index": "up" if self.search_up else "down"}
