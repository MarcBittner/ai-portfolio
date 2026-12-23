"""In-memory state. One shared sample, reset on demand or restart."""
from copy import deepcopy

from . import data, rules


class Refused(Exception):
    pass


class Desk:
    def __init__(self):
        self.reset()

    def reset(self):
        self.today = data.TODAY.isoformat()
        self.servers = deepcopy(data.SERVERS)
        self.windows: dict[str, str] = {}
        self.scan = 1
        self.items = []
        for n, ((server, title, severity, fixed_by), ago) in enumerate(zip(data.FINDINGS, data.FOUND_DAYS_AGO), 1):
            found = data.day(-ago)
            self.items.append({"id": f"POAM-{n:03d}", "server": server, "title": title, "severity": severity,
                               "fixed_by": fixed_by, "control": data.CONTROLS[fixed_by], "found": found,
                               "due": rules.due_date(found, severity), "status": "open", "in_latest_scan": True,
                               "milestone": "", "evidence": ""})
        self.ring = 0
        self.checks: list[dict] = []
        self.repo_fixed = False
        self.log: list[str] = []

    def server(self, sid: str) -> dict:
        for s in self.servers:
            if s["id"] == sid:
                return s
        raise Refused("No such server.")

    def item(self, iid: str) -> dict:
        for i in self.items:
            if i["id"] == iid:
                return i
        raise Refused("No such item.")

    def note(self, text: str):
        self.log.append(text)

    def plan(self):
        before = set(self.windows)
        self.windows = rules.plan(self.servers, data.RELEASES, self.windows, self.today)
        self.note(f"Planned {len(set(self.windows) - before)} patch windows around the release calendar.")

    def set_window(self, sid: str, when: str):
        s = self.server(sid)
        if not s["pending"]:
            raise Refused(f"{sid} has nothing left to patch.")
        why = rules.window_problem(s, when, data.RELEASES, self.windows, self.servers, self.today)
        if why:
            raise Refused(why)
        self.windows[sid] = when
        self.note(f"{sid} moved to {when}.")

    def patched(self, sid: str):
        s = self.server(sid)
        if sid not in self.windows:
            raise Refused(f"Give {sid} a patch window first.")
        s["pending"] = []
        self.note(f"{sid} patched in its {self.windows.pop(sid)} window.")

    def rescan(self):
        self.scan += 1
        patched = {s["id"] for s in self.servers if not s["pending"]}
        cleared = 0
        for i in self.items:
            if i["fixed_by"] == "patch" and i["server"] in patched and i["in_latest_scan"]:
                i["in_latest_scan"] = False
                cleared += 1
        self.note(f"Scan {self.scan} imported: {cleared} findings no longer reported.")

    def close(self, iid: str):
        i = self.item(iid)
        if i["status"] == "closed":
            raise Refused(f"{iid} is already closed.")
        if i["in_latest_scan"]:
            raise Refused(f"Scan {self.scan} still reports this on {i['server']}. An item closes only on scan evidence.")
        i["status"], i["evidence"] = "closed", f"Not reported by scan {self.scan}"
        self.note(f"{iid} closed: {i['evidence'].lower()}.")

    def milestone(self, iid: str, text: str):
        i = self.item(iid)
        if i["status"] == "closed":
            raise Refused(f"{iid} is closed.")
        if not text.strip():
            raise Refused("Write what will be done and by when.")
        i["milestone"] = text.strip()
        self.note(f"{iid} milestone recorded.")

    def run_checks(self):
        ring = self.current_ring()
        self.checks = []
        for name in data.CHECKS:
            fail = name.startswith("R installs") and not self.repo_fixed
            self.checks.append({"name": name, "passed": ring["users"] - (3 if fail else 0), "of": ring["users"],
                                "detail": "The internal repository has no R 4.4 build of the package index." if fail
                                else ""})
        self.note(f"{ring['name']}: smoke checks run on {ring['users']} desktops.")

    def fix_repo(self):
        if not any(c["detail"] for c in self.checks):
            raise Refused("No failing check to fix. Run the checks first.")
        self.repo_fixed, self.checks = True, []
        self.note("Package repository rebuilt for R 4.4.")

    def current_ring(self) -> dict:
        if self.ring >= len(data.RINGS):
            raise Refused("The image is already on every desktop.")
        return data.RINGS[self.ring]

    def promote(self):
        ring = self.current_ring()
        if not self.checks:
            raise Refused(f"Run the smoke checks on {ring['name']} first.")
        failed = [c["name"] for c in self.checks if c["passed"] < c["of"]]
        if failed:
            raise Refused(f"Held at {ring['name']}: '{failed[0]}' is failing.")
        self.ring, self.checks = self.ring + 1, []
        self.note(f"{ring['name']} signed off. Image released to the next group.")

    def facts(self) -> dict:
        closed = sum(i["status"] == "closed" for i in self.items)
        ai = next(c for c in data.COSTS if c["service"] == "Amazon Bedrock")
        return {"patched": sum(not s["pending"] for s in self.servers), "servers": len(self.servers),
                "scheduled": len(self.windows), "closed": closed, "open": len(self.items) - closed,
                "overdue": len(rules.overdue(self.items, self.today)),
                "desktops": sum(r["users"] for r in data.RINGS[:self.ring]),
                "analysts": sum(r["users"] for r in data.RINGS),
                "spend": sum(c["spend"] for c in data.COSTS), "budget": sum(c["budget"] for c in data.COSTS),
                "ai_spend": ai["spend"], "ai_budget": ai["budget"]}

    def state(self) -> dict:
        return {"today": self.today, "scan": self.scan, "windows": self.windows, "releases": data.RELEASES,
                "servers": self.servers, "items": [{**i, "overdue": i["status"] == "open" and i["due"] < self.today}
                                                   for i in self.items],
                "image": data.IMAGE, "rings": data.RINGS, "ring": self.ring, "checks": self.checks,
                "costs": data.COSTS, "facts": self.facts(), "log": self.log[::-1][:8]}
