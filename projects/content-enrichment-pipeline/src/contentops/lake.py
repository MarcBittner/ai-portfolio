"""A small content lake: drafts, published copies, revisions and mutation events (what a CMS webhook is sent)."""

from __future__ import annotations

import copy
import time
from dataclasses import dataclass, field

from . import schema


class LakeError(Exception):
    pass


@dataclass
class Entry:
    draft: dict
    rev: int = 1
    published: dict | None = None
    published_rev: int | None = None
    provenance: dict = field(default_factory=dict)


class Lake:
    def __init__(self) -> None:
        self.entries: dict[str, Entry] = {}
        self.events: list[dict] = []
        self.created = time.time()

    def _emit(self, doc_id: str, op: str, source: str) -> dict:
        ev = {"seq": len(self.events) + 1, "id": doc_id, "type": "article", "op": op, "rev": self.entries[doc_id].rev,
              "source": source}
        self.events.append(ev)
        return ev

    def create(self, doc_id: str, doc: dict, source: str = "editor", strict: bool = True) -> dict:
        if doc_id in self.entries:
            raise LakeError(f"{doc_id} exists")
        errs = schema.validate(doc)
        if strict and errs:
            raise LakeError("; ".join(errs))
        self.entries[doc_id] = Entry(draft=copy.deepcopy(doc))
        return self._emit(doc_id, "create", source)

    def get(self, doc_id: str) -> Entry:
        if doc_id not in self.entries:
            raise LakeError(f"{doc_id} not found")
        return self.entries[doc_id]

    def patch(self, doc_id: str, fields: dict, source: str, provenance: dict | None = None) -> dict:
        e = self.get(doc_id)
        merged = {**e.draft, **fields}
        errs = schema.validate(merged)
        if errs:
            raise LakeError("; ".join(errs))
        e.draft = merged
        e.rev += 1
        for k, v in (provenance or {}).items():
            e.provenance[k] = v
        for k in fields:
            if source == "editor":
                e.provenance.pop(k, None)
        return self._emit(doc_id, "update", source)

    def save(self, doc_id: str, source: str = "editor") -> dict:
        e = self.get(doc_id)
        e.rev += 1
        return self._emit(doc_id, "update", source)

    def publish(self, doc_id: str) -> None:
        e = self.get(doc_id)
        e.published = copy.deepcopy(e.draft)
        e.published_rev = e.rev
