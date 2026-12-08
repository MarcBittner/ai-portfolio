"""Bilingual search over the FTS index with a small glossary expansion."""

from __future__ import annotations

import json
import re

from django.db import connection

from .models import Document
from .store import _CJK, spaced

GLOSSARY = {
    "semiconductor": "半导体", "chip": "芯片", "export": "出口", "rare earth": "稀土",
    "data": "数据", "artificial intelligence": "人工智能", "ai": "人工智能",
    "solar": "光伏", "photovoltaic": "光伏", "property": "房地产", "real estate": "房地产",
    "bond": "债券", "filing": "备案", "license": "许可", "licence": "许可", "loan": "贷款",
    "subsidy": "专项基金", "fund": "基金", "electric vehicle": "新能源汽车",
    "electric vehicles": "新能源汽车", "ev": "新能源汽车", "equipment": "装备",
    "cross-border": "出境", "mortgage": "房地产", "grid": "并网",
}
STOPWORDS = {
    "the", "and", "for", "are", "was", "what", "which", "who", "how", "why", "does", "did", "any",
    "new", "rules", "rule", "from", "with", "that", "this", "notice", "notices", "about", "into",
    "its", "their", "there", "set", "sets",
}
_REVERSE: dict[str, str] = {}
for _en, _zh in GLOSSARY.items():
    _REVERSE.setdefault(_zh, _en)


def _phrase(s: str) -> str:
    return '"' + spaced(s).replace('"', " ").strip() + '"'


def build_query(q: str) -> tuple[str, list[str]]:
    q = q.strip()
    alts: list[str] = []
    expansions: list[str] = []
    for run in re.findall(r"[㐀-鿿]+", q):
        alts.append(_phrase(run))
        if run in _REVERSE:
            alts.append(_phrase(_REVERSE[run]))
            expansions.append(f"{run} → {_REVERSE[run]}")
    latin = _CJK.sub(" ", q).lower()
    for term in sorted(GLOSSARY, key=len, reverse=True):
        if re.search(rf"\b{re.escape(term)}(?:s|ing|ed)?\b", latin):
            alts.append(_phrase(term))
            alts.append(_phrase(GLOSSARY[term]))
            expansions.append(f"{term} → {GLOSSARY[term]}")
            latin = re.sub(rf"\b{re.escape(term)}(?:s|ing|ed)?\b", " ", latin)
    for w in re.findall(r"[a-z0-9]{3,}", latin):
        if w not in STOPWORDS:
            alts.append(_phrase(w))
    return " OR ".join(dict.fromkeys(alts)), expansions


def search(q: str, topic: str = "", limit: int = 10) -> dict:
    match, expansions = build_query(q)
    if not match:
        return {"query": q, "expansions": [], "hits": []}
    with connection.cursor() as c:
        c.execute("SELECT rowid, bm25(doc_fts) FROM doc_fts WHERE doc_fts MATCH %s "
                  "ORDER BY bm25(doc_fts) LIMIT 50", [match])
        rows = c.fetchall()
    docs = {d.pk: d for d in Document.objects.filter(pk__in=[r[0] for r in rows])}
    hits = []
    for rowid, score in rows:
        d = docs.get(rowid)
        if not d:
            continue
        enr = json.loads(d.enrichment) if d.enrichment else {}
        if topic and enr.get("topic") != topic:
            continue
        hits.append({"id": d.pk, "title": d.title, "issuer": d.issuer, "published": d.published,
                     "topic": enr.get("topic", ""), "summary": enr.get("summary", ""),
                     "score": round(-score, 3), "snippet": d.body[:90]})
    return {"query": q, "expansions": expansions, "hits": hits[:limit]}
