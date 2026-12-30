"""Monthly IT records of an invented two-site bank, and the rules that let an exam request close."""

from __future__ import annotations

from copy import deepcopy

PATCH_DAYS = 14
RESTORE_DAYS = 90
REVIEW_DAYS = 365

ROLES = {
    "Wire operations": ["Email", "Core banking", "Wires: send"],
    "Accounting": ["Email", "Core banking", "Ledger: post"],
    "Loan officer": ["Email", "Core banking", "Loan files"],
}

PEOPLE = {
    "rosa": {"name": "Rosa Imani", "move": "Leaver", "when": "left 3 days ago", "from": "Loan officer", "to": None,
             "access": ["Email", "Core banking", "Loan files", "Remote access (VPN)"]},
    "theo": {"name": "Theo Brandt", "move": "Mover", "when": "moved 5 days ago", "from": "Wire operations", "to": "Accounting",
             "access": ["Email", "Core banking", "Wires: send", "Ledger: post"]},
    "priya": {"name": "Priya Nand", "move": "Joiner", "when": "starts Monday", "from": None, "to": "Loan officer",
              "access": []},
}

SERVERS = {
    "teller": {"name": "Teller application server", "open_days": 23},
    "vpn": {"name": "Remote access gateway", "open_days": 19},
    "mail": {"name": "Mail relay", "open_days": 6},
}

SYSTEMS = {
    "core": {"name": "Core banking database", "tested_days": 41, "fails_first": False},
    "files": {"name": "Branch file share", "tested_days": 134, "fails_first": True},
    "phones": {"name": "Phone system settings", "tested_days": 77, "fails_first": False},
}

VENDORS = {
    "core": {"name": "Core processor", "reviewed_days": 120, "uptime": 99.96, "target": 99.9},
    "msp": {"name": "Managed service provider", "reviewed_days": 402, "uptime": 99.1, "target": 99.5},
    "carrier": {"name": "Network carrier", "reviewed_days": 210, "uptime": 99.99, "target": 99.9},
}

TICKETS = [
    {"id": "T-101", "text": "Teller receipt printer offline, second site", "limit": 4, "hours": 2.5, "open": False},
    {"id": "T-102", "text": "Locked out after password change", "limit": 4, "hours": 0.5, "open": False},
    {"id": "T-103", "text": "Video calls drop in the meeting room", "limit": 24, "hours": 31, "open": False},
    {"id": "T-104", "text": "New laptop for a loan officer", "limit": 72, "hours": 20, "open": False},
    {"id": "T-105", "text": "Scanner will not save to the share", "limit": 24, "hours": 9, "open": True},
]

REQUESTS = [
    {"id": "access", "title": "Access is removed within one day of a leaver or role change"},
    {"id": "patching", "title": f"Critical patches are applied within {PATCH_DAYS} days"},
    {"id": "restores", "title": f"Every key system has passed a restore test in {RESTORE_DAYS} days"},
    {"id": "vendors", "title": "Critical vendors are reviewed every year"},
]


class Refused(Exception):
    pass


class Desk:
    def __init__(self) -> None:
        self.people = deepcopy(PEOPLE)
        self.servers = deepcopy(SERVERS)
        self.systems = {k: {**v, "failed": False} for k, v in deepcopy(SYSTEMS).items()}
        self.vendors = {k: {**v, "note": ""} for k, v in deepcopy(VENDORS).items()}
        self.tickets = deepcopy(TICKETS)
        self.closed: dict[str, str] = {}
        self.log: list[str] = []

    @staticmethod
    def extra_access(person: dict) -> list[str]:
        allowed = ROLES.get(person["to"], [])
        return [a for a in person["access"] if a not in allowed]

    def complete(self, person_id: str) -> None:
        p = self.people[person_id]
        removed = self.extra_access(p)
        added = [a for a in ROLES.get(p["to"], []) if a not in p["access"]]
        if not removed and not added:
            raise Refused(f"{p['name']} already has exactly the right access.")
        p["access"] = list(ROLES.get(p["to"], []))
        parts = [f"removed {', '.join(removed)}"] if removed else []
        parts += [f"added {', '.join(added)}"] if added else []
        self.log.append(f"{p['move']} {p['name']}: {'; '.join(parts)}.")

    def patch(self, server_id: str) -> None:
        s = self.servers[server_id]
        if s["open_days"] is None:
            raise Refused(f"{s['name']} has no patch waiting.")
        self.log.append(f"Patched {s['name']} after {s['open_days']} days.")
        s["open_days"] = None

    def restore_test(self, system_id: str) -> None:
        s = self.systems[system_id]
        if s["fails_first"]:
            s["fails_first"], s["failed"] = False, True
            self.log.append(f"Restore of {s['name']} FAILED: the backup job had skipped two folders.")
            return
        fixed = " after the backup job was fixed" if s["failed"] else ""
        s["failed"], s["tested_days"] = False, 0
        self.log.append(f"Restore of {s['name']} passed{fixed}.")

    def review(self, vendor_id: str, note: str) -> None:
        v = self.vendors[vendor_id]
        note = note.strip()
        if v["uptime"] < v["target"] and not note:
            raise Refused(f"{v['name']} missed its service level. Write what was agreed.")
        v["reviewed_days"], v["note"] = 0, note
        self.log.append(f"Reviewed {v['name']}: {v['uptime']}% against {v['target']}%. {note}".strip())

    def resolve(self, ticket_id: str) -> None:
        t = next((t for t in self.tickets if t["id"] == ticket_id), None)
        if t is None:
            raise KeyError(ticket_id)
        if not t["open"]:
            raise Refused(f"{ticket_id} is already resolved.")
        t["open"] = False
        self.log.append(f"Resolved {ticket_id} in {t['hours']} hours.")

    def gaps(self, request_id: str) -> list[str]:
        if request_id == "access":
            return [f"{p['name']} still has {', '.join(self.extra_access(p))}"
                    for p in self.people.values() if self.extra_access(p)]
        if request_id == "patching":
            return [f"{s['name']}: critical patch open {s['open_days']} days"
                    for s in self.servers.values() if (s["open_days"] or 0) > PATCH_DAYS]
        if request_id == "restores":
            return [f"{s['name']}: last restore test failed" if s["failed"]
                    else f"{s['name']}: last passed {s['tested_days']} days ago"
                    for s in self.systems.values() if s["failed"] or s["tested_days"] > RESTORE_DAYS]
        return [f"{v['name']}: last review {v['reviewed_days']} days ago"
                for v in self.vendors.values() if v["reviewed_days"] > REVIEW_DAYS]

    def evidence(self, request_id: str) -> str:
        if request_id == "access":
            moved = [p for p in self.people.values() if p["move"] != "Joiner"]
            return f"{len(moved)} leavers and movers checked, 0 open. " + " ".join(
                f"{p['name']}: {', '.join(p['access']) or 'no access'}." for p in moved)
        if request_id == "patching":
            return "; ".join(f"{s['name']}: {'patched' if s['open_days'] is None else 'within limit'}"
                             for s in self.servers.values())
        if request_id == "restores":
            return "; ".join(f"{s['name']}: passed {s['tested_days']} days ago" for s in self.systems.values())
        return "; ".join(f"{v['name']}: reviewed {v['reviewed_days']} days ago" for v in self.vendors.values())

    def close(self, request_id: str) -> str:
        gaps = self.gaps(request_id)
        if gaps:
            raise Refused("Not closed. " + "; ".join(gaps) + ".")
        self.closed[request_id] = self.evidence(request_id)
        return self.closed[request_id]

    def requests(self) -> list[dict]:
        out = []
        for r in REQUESTS:
            done = r["id"] in self.closed and not self.gaps(r["id"])
            out.append({**r, "status": "closed" if done else "open", "evidence": self.closed[r["id"]] if done else ""})
        return out

    def indicators(self) -> list[dict]:
        resolved = [t for t in self.tickets if not t["open"]]
        met = round(100 * sum(t["hours"] <= t["limit"] for t in resolved) / len(resolved))
        rows = [("Leavers and movers with access left", len(self.gaps("access"))),
                ("Critical patches overdue", len(self.gaps("patching"))),
                ("Systems without a good restore test", len(self.gaps("restores"))),
                ("Vendor reviews overdue", len(self.gaps("vendors")))]
        out = [{"label": label, "value": str(n), "good": n == 0} for label, n in rows]
        out.append({"label": "Tickets resolved in time (target 90%)", "value": f"{met}%", "good": met >= 90})
        return out

    def report(self) -> str:
        closed = sum(r["status"] == "closed" for r in self.requests())
        lines = ["IT operations, this month (invented data)", ""]
        lines += [f"{'OK  ' if i['good'] else 'RISK'}  {i['label']}: {i['value']}" for i in self.indicators()]
        lines += ["", f"Exam requests closed: {closed} of {len(REQUESTS)}"]
        risks = [g for r in REQUESTS for g in self.gaps(r["id"])]
        lines += ["", "Needs a decision or work:"] + ([f"- {g}" for g in risks] or ["- nothing open"])
        lines += ["", "Done since the month began:"] + ([f"- {e}" for e in self.log] or ["- nothing yet"])
        return "\n".join(lines)
