"""Who may open what. Permissions use the field names of Glean's indexing interface."""
import hashlib
import json
from dataclasses import dataclass, replace
from pathlib import Path

HERE = Path(__file__).parent / "data"


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def fingerprint(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


@dataclass(frozen=True)
class Company:
    users: dict
    memberships: list
    documents: list
    questions: list
    instructions: dict

    def without(self, doc_id: str) -> "Company":
        return replace(self, documents=[d for d in self.documents if d["id"] != doc_id])

    def sentence(self, version: str) -> str:
        every = [self.instructions["in_use"], *self.instructions["new"]]
        return next(i["text"] for i in every if i["id"] == version)


def load() -> Company:
    company = read("company.json")
    return Company({u["id"]: u for u in company["users"]}, company["memberships"], read("documents.json"),
                   read("questions.json"), read("instructions.json"))


def groups_of(data: Company, user: str) -> set[str]:
    found = {m["groupName"] for m in data.memberships if m.get("memberUserId") == user}
    while True:
        outer = {m["groupName"] for m in data.memberships if m.get("memberGroupName") in found} - found
        if not outer:
            return found
        found |= outer


def can_open(data: Company, user: str, doc: dict) -> bool:
    allowed = doc["permissions"]
    return bool(allowed.get("allowAllDatasourceUsersAccess")
                or any(u["datasourceUserId"] == user for u in allowed.get("allowedUsers", []))
                or groups_of(data, user) & set(allowed.get("allowedGroups", [])))


def readable(data: Company, user: str) -> list[dict]:
    """Approved, current documents this person may open."""
    approved = [d for d in data.documents if d["status"] == "approved"]
    latest = {}
    for d in approved:
        latest[d["family"]] = max(latest.get(d["family"], 0), d["version"])
    return [d for d in approved if d["version"] == latest[d["family"]] and can_open(data, user, d)]
