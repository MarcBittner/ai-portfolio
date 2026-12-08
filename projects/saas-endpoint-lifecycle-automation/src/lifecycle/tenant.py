"""In-memory stand-ins for the identity provider, SaaS apps and endpoint managers, plus the audit chain."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from lifecycle.corpus import DEVICE_POLICY, DOMAIN, ORPHANS, PEOPLE, ROLE_MATRIX, STALE_PATCH


def email_of(name: str) -> str:
    return name.lower().replace(" ", ".").replace("'", "") + "@" + DOMAIN


def account_for(name: str, dept: str, os_: str, extras: list[str], patch_days: int = 3) -> dict:
    role = ROLE_MATRIX[dept]
    return {
        "name": name, "dept": dept, "manager": None,
        "okta": {"status": "ACTIVE", "groups": sorted(set(role["groups"]) | set(extras)), "sessions": 1},
        "apps": list(role["apps"]), "channels": list(role["channels"]),
        "m365": role["m365"], "google": "active",
        "device": {"os": os_, "mdm": DEVICE_POLICY[os_]["mdm"], "state": "enrolled",
                   "patch_days": patch_days},
    }


@dataclass
class Tenant:
    accounts: dict[str, dict] = field(default_factory=dict)
    hr: dict[str, dict] = field(default_factory=dict)
    audit: list[dict] = field(default_factory=list)
    done: set[str] = field(default_factory=set)

    @classmethod
    def seeded(cls) -> Tenant:
        t = cls()
        for p in PEOPLE + ORPHANS:
            acc = account_for(p["name"], p["dept"], p["os"], p.get("extras", []),
                              STALE_PATCH.get(p["name"], 3))
            acc["manager"] = p["manager"]
            acc["okta"]["groups"] = sorted(set(acc["okta"]["groups"]) | set(p.get("unapproved", [])))
            t.accounts[email_of(p["name"])] = acc
            t.hr[p["name"]] = {"dept": p["dept"], "manager": p["manager"], "os": p["os"],
                               "status": p.get("hr_status", "active"),
                               "approved_extras": list(p.get("extras", [])),
                               "legal_hold": p.get("legal_hold", False),
                               "terminated_days_ago": p.get("terminated_days_ago")}
        return t

    def find(self, name: str) -> dict | None:
        return self.accounts.get(email_of(name))

    def log(self, actor: str, system: str, action: str, target: str, result: str) -> dict:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 16
        body = {"seq": len(self.audit) + 1, "actor": actor, "system": system, "action": action,
                "target": target, "result": result}
        digest = hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()[:16]
        entry = {**body, "prev": prev, "hash": digest}
        self.audit.append(entry)
        return entry

    def verify_chain(self) -> dict:
        prev = "0" * 16
        for e in self.audit:
            body = {k: e[k] for k in ("seq", "actor", "system", "action", "target", "result")}
            want = hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()[:16]
            if e["prev"] != prev or e["hash"] != want:
                return {"ok": False, "first_bad_seq": e["seq"], "entries": len(self.audit)}
            prev = e["hash"]
        return {"ok": True, "first_bad_seq": None, "entries": len(self.audit)}
