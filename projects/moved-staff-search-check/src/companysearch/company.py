"""The made-up company, and who may open each file in the place the files are kept."""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import acl

PERSON = "ana"
CHANGES = {
    "move": "Ana moves from Finance to Sales",
    "unshare": "The Finance pay review is no longer shared with Ana",
}


@dataclass(frozen=True)
class Company:
    people: dict
    documents: dict
    questions: list

    def truth(self, change):
        """Reader lists as the file share holds them after a change; None means before any change."""
        if change is not None and change not in CHANGES:
            raise KeyError(change)
        readers = {}
        for doc_id, doc in self.documents.items():
            users = list(doc["users"])
            if change == "move" and doc["team"] == "finance":
                users.remove(PERSON)
            elif change == "move" and doc["team"] == "sales":
                users.append(PERSON)
            elif change == "unshare" and doc_id == "pay-review-notes":
                users.remove(PERSON)
            readers[doc_id] = acl.acl_info(users, doc["groups"])
        return readers


@lru_cache(maxsize=1)
def load():
    raw = json.loads(Path(__file__).with_name("company.json").read_text())
    return Company(raw["people"], {d["id"]: d for d in raw["documents"]}, raw["questions"])
