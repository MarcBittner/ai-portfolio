"""One shared table. Every read and write goes through a Scope bound to the caller's tenant.

`flaws` exists so the demo can switch a guard off and show the attack suite noticing.
"""

from __future__ import annotations

import json
import sqlite3

FLAWS = {
    "include": "_include follows references without the tenant filter",
    "param": "a ?tenant= query parameter overrides the caller's token",
    "export": "bulk export forgets the tenant filter",
}


class Store:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("CREATE TABLE r (tenant TEXT NOT NULL, type TEXT NOT NULL, id TEXT NOT NULL, "
                        "body TEXT NOT NULL, PRIMARY KEY (tenant, type, id))")
        self.audit: list[dict] = []

    def scope(self, tenant: str, flaws: frozenset[str] = frozenset()) -> Scope:
        return Scope(self, tenant, flaws)


class Scope:
    def __init__(self, store: Store, tenant: str, flaws: frozenset[str]) -> None:
        self.store, self.tenant, self.flaws = store, tenant, flaws

    def _log(self, action: str, n: int) -> None:
        self.store.audit.append({"tenant": self.tenant, "action": action, "returned": n})
        del self.store.audit[:-200]

    def put(self, resources: list[dict]) -> None:
        self.store.db.executemany(
            "INSERT OR REPLACE INTO r VALUES (?,?,?,?)",
            [(self.tenant, r["resourceType"], r["id"], json.dumps(r)) for r in resources])
        self._log("load", len(resources))

    def read(self, rtype: str, rid: str) -> dict | None:
        row = self.store.db.execute("SELECT body FROM r WHERE tenant=? AND type=? AND id=?",
                                    (self.tenant, rtype, rid)).fetchone()
        self._log(f"read {rtype}/{rid}", 1 if row else 0)
        return json.loads(row[0]) if row else None

    def search(self, rtype: str, params: dict[str, str] | None = None) -> list[dict]:
        params = dict(params or {})
        tenant = params.pop("tenant", None) if "param" in self.flaws else None
        params.pop("tenant", None)
        include = params.pop("_include", None)
        rows = self.store.db.execute("SELECT body FROM r WHERE tenant=? AND type=? ORDER BY id",
                                     (tenant or self.tenant, rtype)).fetchall()
        found = [res for res in (json.loads(b) for (b,) in rows) if _matches(res, params)]
        if include:
            found += self._included(found)
        self._log(f"search {rtype} {params}", len(found))
        return found

    def _included(self, found: list[dict]) -> list[dict]:
        extra = []
        for ref in sorted({r.get("patient", {}).get("reference", "") for r in found} - {""}):
            pid = ref.split("/")[-1]
            sql, args = "SELECT body FROM r WHERE type='Patient' AND id=?", [pid]
            if "include" not in self.flaws:
                sql += " AND tenant=?"
                args.append(self.tenant)
            extra += [json.loads(b) for (b,) in self.store.db.execute(sql, args)]
        return extra

    def export(self) -> list[dict]:
        if "export" in self.flaws:
            rows = self.store.db.execute("SELECT body FROM r").fetchall()
        else:
            rows = self.store.db.execute("SELECT body FROM r WHERE tenant=?", (self.tenant,)).fetchall()
        self._log("export", len(rows))
        return [json.loads(b) for (b,) in rows]


def _matches(res: dict, params: dict[str, str]) -> bool:
    for key, want in params.items():
        if key == "code":
            codes = [c["code"] for d in res.get("diagnosis", []) for c in d["diagnosisCodeableConcept"]["coding"]]
            if not any(c.startswith(want) for c in codes):
                return False
        elif key == "family":
            if want.lower() not in str(res.get("name", [{}])[0].get("family", "")).lower():
                return False
        elif key == "patient":
            if res.get("patient", {}).get("reference") != f"Patient/{want.split('/')[-1]}":
                return False
        elif key == "date-from":
            if res.get("billablePeriod", {}).get("start", "") < want:
                return False
        else:
            return False
    return True
