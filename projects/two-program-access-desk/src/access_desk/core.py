from __future__ import annotations

from copy import deepcopy

from . import seed

SIDES = ("Kestrel", "Tidewater")


class Refused(Exception):
    pass


class Desk:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.people = {
            p[0]: {"id": p[0], "name": p[1], "company": p[2], "team": p[3], "status": p[4], "last_day": p[5]}
            for p in seed.PEOPLE
        }
        self.accounts = {
            a[0]: {"id": a[0], "person": a[1], "app": a[2], "side": a[3], "role": a[4], "mfa": a[5], "idle_days": a[6],
                   "active": True, "decision": None, "note": ""}
            for a in seed.ACCOUNTS
        }
        self.macs = {
            m[1]: {"id": m[0], "person": m[1], "model": m[2], "filevault": m[3], "macos": m[4], "lock_minutes": m[5],
                   "locked": False}
            for m in seed.MACS
        }
        self.policy_pending = set(seed.POLICY_PENDING)
        self.training_pending = set(seed.TRAINING_PENDING)
        self.findings: dict[str, dict] = {}
        self.log: list[dict] = []

    def record(self, controls: list[str], subject: str, action: str) -> None:
        self.log.append({"n": len(self.log) + 1, "date": seed.TODAY, "controls": controls,
                         "subject": subject, "action": action})

    def label(self, account: dict) -> str:
        return f"{self.people[account['person']]['name']}, {account['app']} ({account['side']})"

    def flags(self, account: dict) -> list[str]:
        if not account["active"]:
            return []
        person = self.people[account["person"]]
        out = []
        if person["status"] == "leaving" and person["last_day"] < seed.TODAY:
            out.append("Left, account still on")
        if not account["mfa"]:
            out.append("No second factor")
        privileged = "admin" in account["role"].lower() or account["role"] == "Owner"
        if privileged and account["id"] not in seed.APPROVED_ADMINS:
            out.append("Admin with no approval")
        if account["idle_days"] > 90:
            out.append(f"Unused {account['idle_days']} days")
        return out

    def access_rows(self) -> list[dict]:
        return [
            {**a, "name": self.people[a["person"]]["name"], "flags": self.flags(a),
             "manual": a["app"] in seed.MANUAL_APPS}
            for a in self.accounts.values()
        ]

    def decide(self, account_id: str, decision: str, note: str) -> None:
        account = self.accounts[account_id]
        note = note.strip()
        if not account["active"]:
            raise Refused("This account is already removed.")
        if decision == "keep":
            if self.people[account["person"]]["status"] == "leaving":
                raise Refused("This person is leaving. The account cannot be kept.")
            if self.flags(account) and not note:
                raise Refused("This account is flagged. Say why it stays in the Reason box.")
        elif account["app"] in seed.MANUAL_APPS and not note:
            raise Refused(f"{account['app']} has no admin API. Remove the seat there, then say what you did.")
        account["decision"], account["note"] = decision, note
        if decision == "remove":
            account["active"] = False
        how = "kept" if decision == "keep" else "removed"
        self.record(["C4"] + (["C1"] if self.people[account["person"]]["status"] == "leaving" else []),
                    self.label(account), f"Access {how}" + (f": {note}" if note else ""))

    def offboard(self, person_id: str) -> list[dict]:
        person = self.people[person_id]
        if person["status"] != "leaving":
            raise Refused("People Operations has not marked this person as leaving.")
        mine = sorted((a for a in self.accounts.values() if a["person"] == person_id),
                      key=lambda a: a["app"] != "Google Workspace")
        steps = []
        for a in mine:
            step = {"step": f"{a['app']} ({a['side']})", "account": a["id"]}
            if not a["active"]:
                step["result"] = "Already removed"
            elif a["app"] in seed.MANUAL_APPS:
                step["result"] = "Needs a person: no admin API"
            else:
                first = "Suspended, sessions ended" if a["app"] == "Google Workspace" else "Seat removed"
                a["active"], a["decision"] = False, "remove"
                self.record(["C1"], self.label(a), first)
                step["result"] = first
            steps.append(step)
        mac = self.macs[person_id]
        if not mac["locked"]:
            mac["locked"] = True
            self.record(["C1", "C5"], f"{person['name']}, {mac['model']}", "Mac locked, return requested")
        steps.append({"step": f"Mac: {mac['model']}", "account": None, "result": "Locked, return requested"})
        return steps

    def failures(self, test: str) -> list[str]:
        live = [a for a in self.accounts.values() if a["active"]]
        name = lambda pid: self.people[pid]["name"]  # noqa: E731
        if test == "leavers":
            return [self.label(a) for a in live if "Left, account still on" in self.flags(a)]
        if test == "mfa":
            return [self.label(a) for a in live if not a["mfa"]]
        if test == "admins":
            return [self.label(a) for a in live if "Admin with no approval" in self.flags(a)]
        if test == "review":
            return [self.label(a) for a in live if a["decision"] is None]
        if test == "macs":
            out = []
            for m in self.macs.values():
                if m["locked"]:
                    continue
                why = []
                if not m["filevault"]:
                    why.append("disk not encrypted")
                if tuple(int(x) for x in m["macos"].split(".")) < seed.MIN_MACOS:
                    why.append(f"macOS {m['macos']} is old")
                if m["lock_minutes"] > seed.MAX_LOCK_MINUTES:
                    why.append(f"screen locks after {m['lock_minutes']} min")
                if why:
                    out.append(f"{name(m['person'])}, {m['model']}: {', '.join(why)}")
            return out
        pending = self.policy_pending if test == "policy" else self.training_pending
        return [name(p) for p in sorted(pending) if self.people[p]["status"] == "active"]

    def controls(self) -> list[dict]:
        out = []
        for cid, title, criterion, kestrel, tidewater, owner, test in seed.CONTROLS:
            failing = self.failures(test)
            finding = self.findings.get(cid)
            out.append({"id": cid, "name": title, "criterion": criterion, "Kestrel": kestrel, "Tidewater": tidewater,
                        "owner": owner, "passing": not failing, "failing": failing,
                        "finding": deepcopy(finding) if finding else None,
                        "evidence": sum(cid in e["controls"] for e in self.log)})
        return out

    def open_finding(self, control_id: str, plan: str) -> None:
        control = next((c for c in self.controls() if c["id"] == control_id), None)
        if control is None:
            raise KeyError(control_id)
        if control["passing"]:
            raise Refused("This control passes. There is nothing to raise.")
        if not plan.strip():
            raise Refused("Write what will be done and by when.")
        self.findings[control_id] = {"state": "open", "plan": plan.strip()}
        self.record([control_id], control["name"], f"Finding opened: {plan.strip()}")

    def verify_finding(self, control_id: str) -> None:
        finding = self.findings[control_id]
        control = next(c for c in self.controls() if c["id"] == control_id)
        if not control["passing"]:
            raise Refused(f"Still failing for {len(control['failing'])}. The finding stays open.")
        finding["state"] = "closed"
        self.record([control_id], control["name"], "Finding closed: check re-run and passed")

    def summary(self) -> dict:
        controls = self.controls()
        return {
            "leaver_accounts": len(self.failures("leavers")),
            "undecided": len(self.failures("review")),
            "failing_controls": sum(not c["passing"] for c in controls),
            "controls": len(controls),
        }

    def pack(self, side: str) -> dict:
        """The evidence for one company's program, numbered with that program's control ids."""
        if side not in SIDES:
            raise KeyError(side)
        controls = self.controls()
        ids = {c["id"]: c[side] for c in controls}
        return {
            "program": f"{side} SOC 2", "as_of": seed.TODAY,
            "controls": [
                {"control": ids[c["id"]], "criterion": c["criterion"], "name": c["name"], "owner": c["owner"],
                 "result": "pass" if c["passing"] else "exception", "exceptions": c["failing"],
                 "finding": c["finding"],
                 "evidence": [{"date": e["date"], "subject": e["subject"], "action": e["action"]}
                              for e in self.log if c["id"] in e["controls"]]}
                for c in controls
            ],
        }
