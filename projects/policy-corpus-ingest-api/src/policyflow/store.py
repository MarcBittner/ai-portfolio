"""Storage: Django model for the records, one SQLite FTS5 table for search. CJK text is indexed
one character per token, so a two-character Chinese word is a phrase and needs no segmenter."""

from __future__ import annotations

import json
import re

from django.core.management import call_command
from django.db import connection

from .models import Document
from .parsers import PARSERS, content_hash
from .sources import SOURCES

_CJK = re.compile(r"([㐀-鿿])")


def spaced(text: str) -> str:
    return _CJK.sub(r" \1 ", text)


def init_db() -> None:
    call_command("migrate", run_syncdb=True, verbosity=0)
    with connection.cursor() as c:
        c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS doc_fts USING fts5(text, "
                  "tokenize='unicode61 remove_diacritics 2')")


def reset() -> None:
    Document.objects.all().delete()
    with connection.cursor() as c:
        c.execute("DELETE FROM doc_fts")


def index(doc: Document) -> None:
    enr = json.loads(doc.enrichment) if doc.enrichment else {}
    text = spaced(doc.title + " " + doc.body) + " " + enr.get("summary", "") + " " + enr.get(
        "topic", "")
    with connection.cursor() as c:
        c.execute("DELETE FROM doc_fts WHERE rowid = %s", [doc.pk])
        c.execute("INSERT INTO doc_fts(rowid, text) VALUES (%s, %s)", [doc.pk, text])


def ingest(source_id: str) -> dict:
    src = SOURCES[source_id]
    records = PARSERS[src["format"]](src["body"])
    created, dups = [], []
    for r in records:
        h = content_hash(r["title"], r["body"])
        existing = Document.objects.filter(content_hash=h).first()
        if existing:
            seen = [s for s in existing.seen_in.split(",") if s]
            if source_id not in seen:
                existing.seen_in = ",".join(seen + [source_id])
                existing.save(update_fields=["seen_in"])
            dups.append({"title": r["title"], "duplicate_of": existing.pk,
                         "first_seen_in": existing.source})
            continue
        d = Document.objects.create(source=source_id, seen_in=source_id, content_hash=h, **r)
        index(d)
        created.append(d.pk)
    return {"source": source_id, "format": src["format"], "parsed": len(records),
            "new_ids": created, "duplicates": dups}


def as_dict(d: Document, full: bool = False) -> dict:
    out = {"id": d.pk, "title": d.title, "issuer": d.issuer, "number": d.number,
           "published": d.published, "source": d.source,
           "seen_in": [s for s in d.seen_in.split(",") if s],
           "enrichment": json.loads(d.enrichment) if d.enrichment else None}
    if full:
        out["body"] = d.body
    return out
