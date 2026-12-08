"""A small search engine over synthetic documents: an IVF vector index (approximate),
an exact scan, BM25 full-text with a configurable tokenizer, attribute filters and a
declared latency cost model. Latencies are modelled, not measured."""

from __future__ import annotations

import hashlib
import math
import re
from functools import cache

DIM = 24
COLD_MS_PER_CLUSTER = 30.0
WARM_MS_PER_CLUSTER = 2.0
RTT_MS = 8.0
MS_PER_ROW = 0.12
MS_PER_KB = 0.5

NORMALIZED_TOKENIZER = {"lowercase": True, "split": "alnum", "stem": True}


@cache
def _token_vec(token: str) -> tuple[float, ...]:
    h = hashlib.sha256(token.encode()).digest()
    return tuple((h[i] - 127.5) / 127.5 for i in range(DIM))


def stem(tok: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if tok.endswith(suf) and len(tok) - len(suf) >= 3:
            base = tok[: -len(suf)]
            return base[:-1] if suf in ("ing", "ed") and base[-1] == base[-2] else base
    return tok


def tokenize(text: str, cfg: dict) -> list[str]:
    toks = re.findall(r"[A-Za-z0-9]+", text) if cfg["split"] == "alnum" else text.split()
    if cfg["lowercase"]:
        toks = [t.lower() for t in toks]
    if cfg["stem"]:
        toks = [stem(t) for t in toks]
    return toks


def embed(text: str, normalized: bool) -> list[float]:
    v = [0.0] * DIM
    for t in tokenize(text, NORMALIZED_TOKENIZER):
        for i, x in enumerate(_token_vec(t)):
            v[i] += x
    return _unit(v) if normalized else v


def norm(v: list[float]) -> float:
    return math.sqrt(sum(x * x for x in v))


def _unit(v: list[float]) -> list[float]:
    n = norm(v) or 1.0
    return [x / n for x in v]


def distance(metric: str, a: list[float], b: list[float]) -> float:
    if metric == "cosine_distance":
        return 1.0 - sum(x * y for x, y in zip(a, b, strict=True)) / ((norm(a) * norm(b)) or 1.0)
    if metric == "euclidean_squared":
        return sum((x - y) ** 2 for x, y in zip(a, b, strict=True))
    raise ValueError(f"unknown metric {metric!r}")


def matches(doc: dict, filters: dict) -> bool:
    for k, want in filters.items():
        have = doc["attrs"].get(k)
        if (have not in want) if isinstance(want, list) else (have != want):
            return False
    return True


def payload_bytes(doc: dict, include) -> int:
    if include == "all":
        return len(doc["title"]) + len(doc["body"]) + sum(len(str(v)) for v in doc["attrs"].values())
    return sum(len(doc["title"]) if f == "title" else len(doc["body"]) if f == "body"
               else len(str(doc["attrs"].get(f, ""))) for f in include or [])


def latency(clusters: int, rows: int, nbytes: int, cold: bool) -> float:
    per = COLD_MS_PER_CLUSTER if cold else WARM_MS_PER_CLUSTER
    return round(RTT_MS + clusters * per + rows * MS_PER_ROW + nbytes / 1024 * MS_PER_KB, 1)


class Index:
    def __init__(self, docs: list[dict], cfg: dict):
        self.docs = docs
        self.cfg = cfg
        self.by_id = {d["id"]: d for d in docs}
        self.vecs = {d["id"]: embed(d["title"] + " " + d["body"], cfg["normalized"]) for d in docs}
        self.k = cfg["clusters"]
        self._cluster()
        self._bm25()

    def _cluster(self) -> None:
        ids = [d["id"] for d in self.docs]
        step = max(1, len(ids) // self.k)
        cents = [list(self.vecs[ids[i * step]]) for i in range(self.k)]
        assign: dict[str, int] = {}
        for _ in range(5):
            assign = {i: min(range(self.k), key=lambda c, i=i: distance(
                "euclidean_squared", self.vecs[i], cents[c])) for i in ids}
            for c in range(self.k):
                members = [self.vecs[i] for i in ids if assign[i] == c]
                if members:
                    cents[c] = [sum(m[j] for m in members) / len(members) for j in range(DIM)]
        self.cents = cents
        self.members: dict[int, list[str]] = {c: [] for c in range(self.k)}
        for i in ids:
            self.members[assign[i]].append(i)

    def _bm25(self) -> None:
        tk = self.cfg["tokenizer"]
        self.tf: dict[str, dict[str, int]] = {}
        df: dict[str, int] = {}
        for d in self.docs:
            counts: dict[str, int] = {}
            for t in tokenize(d["title"] + " " + d["body"], tk):
                counts[t] = counts.get(t, 0) + 1
            self.tf[d["id"]] = counts
            for t in counts:
                df[t] = df.get(t, 0) + 1
        self.df = df
        self.avg = sum(sum(c.values()) for c in self.tf.values()) / max(1, len(self.docs))

    def stats(self, filters: dict) -> dict:
        norms = [norm(v) for v in self.vecs.values()]
        n_match = sum(1 for d in self.docs if matches(d, filters))
        return {"docs": len(self.docs), "clusters": self.k,
                "filter_selectivity": round(n_match / len(self.docs), 3),
                "norm_spread": round(max(norms) / max(min(norms), 1e-9), 1)}

    def vector(self, text: str, *, top_k: int, filters: dict, nprobe: int,
               filter_mode: str, metric: str | None = None, exact: bool = False) -> dict:
        metric = metric or self.cfg["metric"]
        q = embed(text, self.cfg["normalized"])
        if exact:
            cids = list(range(self.k))
        else:
            cids = sorted(range(self.k), key=lambda c: distance(
                "euclidean_squared", q, self.cents[c]))[: max(1, min(nprobe, self.k))]
        scanned = [i for c in cids for i in self.members[c]]
        if filter_mode == "pre" or exact:
            scanned = [i for i in scanned if matches(self.by_id[i], filters)]
        ranked = sorted(scanned, key=lambda i: (distance(metric, q, self.vecs[i]), i))[:top_k]
        if filter_mode == "post" and not exact:
            ranked = [i for i in ranked if matches(self.by_id[i], filters)]
        return {"ids": ranked, "clusters_probed": len(cids), "scanned": len(scanned)}

    def fulltext(self, text: str, *, top_k: int, filters: dict) -> dict:
        tk = self.cfg["tokenizer"]
        q = set(tokenize(text, tk))
        n = len(self.docs)
        scores = {}
        for d in self.docs:
            if not matches(d, filters):
                continue
            tf, dl = self.tf[d["id"]], sum(self.tf[d["id"]].values())
            s = 0.0
            for t in q:
                f = tf.get(t, 0)
                if f:
                    idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                    s += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * dl / self.avg))
            if s > 0:
                scores[d["id"]] = s
        ranked = sorted(scores, key=lambda i: (-scores[i], i))[:top_k]
        return {"ids": ranked, "clusters_probed": 0, "scanned": n}


def run_query(index: Index, query: dict, *, exact_metric: str | None = None) -> dict:
    """Runs one query as a customer would send it and returns ids, rows and modelled latency."""
    if query["mode"] == "fts":
        r = index.fulltext(query["text"], top_k=query["top_k"], filters=query.get("filters", {}))
    else:
        r = index.vector(query["text"], top_k=query["top_k"], filters=query.get("filters", {}),
                         nprobe=query.get("nprobe", 4), filter_mode=query.get("filter_mode", "post"),
                         metric=exact_metric, exact=exact_metric is not None)
    nbytes = sum(payload_bytes(index.by_id[i], query.get("include_attributes", ["title"]))
                 for i in r["ids"])
    r["rows"] = len(r["ids"])
    r["bytes"] = nbytes
    r["warm_ms"] = latency(r["clusters_probed"], r["rows"], nbytes, False)
    r["cold_ms"] = latency(r["clusters_probed"], r["rows"], nbytes, True)
    return r
