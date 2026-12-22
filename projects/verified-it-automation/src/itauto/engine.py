"""Plan from the HR record, change one thing at a time, then read the system back before calling it done."""
import hashlib
import json
from datetime import UTC, datetime

from . import company
from .intake import APPS

MAX_ATTEMPTS = 3
MINUTES_PER_STEP = 4
IDLE_LIMIT = 60
FAULTS = {
    "google-429": "Google Workspace rate limits the next 2 changes",
    "slack-silent": "Slack answers OK to the next change but does not make it",
    "device-offline": "Device manager cannot reach laptops",
}
REMOVE_ORDER = ["account", "sessions", "role:", "channel:", "group:", "unlocked", "drive-files", "app:"]
ADD_ORDER = ["account", "group:", "channel:", "enrolled", "unlocked", "role:", "app:", "mfa", "sessions"]


class Refused(Exception):
    pass


class VendorError(Exception):
    pass


def privileged(system: str, fact: str) -> bool:
    return system == "aws" and fact.startswith("role:prod")


def describe(system: str, fact: str, present: bool) -> str:
    app_name = {"google": "Google", "slack": "Slack"}.get(system, system)
    kind, _, name = fact.partition(":")
    on, off = {
        "account": (f"Create {app_name} account", f"Disable {app_name} account"),
        "sessions": ("Restore sessions", "Sign out every session"),
        "mfa-device": ("Register authenticator", "Remove old authenticator"),
        "mfa-setup-link": ("Send authenticator setup link", "Withdraw setup link"),
        "group": (f"Add to group {name}", f"Remove from group {name}"),
        "channel": (f"Add to channel {name}", f"Remove from channel {name}"),
        "role": (f"Grant AWS role {name}", f"Revoke AWS role {name}"),
        "app": (f"Assign {name} licence", f"Reclaim {name} licence"),
        "enrolled": ("Enroll laptop", "Release laptop"),
        "unlocked": ("Hand over laptop unlocked", "Lock laptop"),
        "drive-files": ("Give Drive files", "Move Drive files to manager"),
    }[kind]
    return on if present else off


def _rank(order: list[str], fact: str) -> int:
    return next((i for i, p in enumerate(order) if fact.startswith(p)), len(order))


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


class Desk:
    def __init__(self) -> None:
        self.facts = company.starting_facts()
        self.faults: dict[str, int] = {}
        self.requested: set[tuple[str, str]] = set()
        self.runs: list[dict] = []
        self.audit: list[dict] = []
        self._seq = 0

    # -- audit -----------------------------------------------------------------
    def log(self, run_id: str, event: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        entry = {"n": len(self.audit) + 1, "at": _now(), "run": run_id, "event": event, "prev": prev}
        entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
        self.audit.append(entry)

    def audit_intact(self) -> bool:
        prev = "0" * 64
        for e in self.audit:
            body = {k: v for k, v in e.items() if k != "hash"}
            if body["prev"] != prev or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != e["hash"]:
                return False
            prev = e["hash"]
        return True

    # -- planning --------------------------------------------------------------
    def diff(self, name: str) -> list[tuple[str, str, bool]]:
        """(system, fact, should_exist) for everything that differs from the HR record."""
        role, _, _, status = company.PEOPLE[name]
        have = self.facts[name]
        if status == "left":
            keep = {("device", "enrolled")}
            removals = sorted(have - keep, key=lambda f: (_rank(REMOVE_ORDER, f[1]), f))
            return [(s, f, False) for s, f in removals]
        want = company.role_facts(role)
        want = {f for f in want if not (f[1].startswith("app:") and company.IDLE_DAYS.get((name, f[1][4:]), 0) > IDLE_LIMIT)}
        extra = {f for f in have - want
                 if not f[1].startswith(("mfa", "sessions")) and (name, f[1]) not in self.requested}
        adds = sorted(want - have, key=lambda f: (_rank(ADD_ORDER, f[1]), f))
        drops = sorted(extra, key=lambda f: (_rank(REMOVE_ORDER, f[1]), f))
        return [(s, f, True) for s, f in adds] + [(s, f, False) for s, f in drops]

    def new_run(self, kind: str, title: str, name: str, changes: list[tuple[str, str, bool]], source: str,
                requester: str, note: str = "") -> dict:
        if len(self.runs) >= 60:
            raise Refused("This shared demo is full. Press Reset demo.")
        self._seq += 1
        run = {"id": f"RUN-{self._seq:03d}", "kind": kind, "title": title, "person": name, "source": source,
               "requester": requester, "note": note, "approved_by": "", "status": "", "handoff": "",
               "steps": [self._step(name, *c) for c in changes]}
        self.runs.append(run)
        self.log(run["id"], f"opened: {title} (from {source}, {len(changes)} changes planned)")
        return run

    def _step(self, name: str, system: str, fact: str, present: bool, holder: str = "") -> dict:
        who = holder or name
        return {"system": system, "fact": fact, "present": present, "person": who,
                "label": f"{describe(system, fact, present)}: {who}",
                "approval": present and privileged(system, fact), "state": "pending", "attempts": [], "before": "",
                "after": ""}

    def license_changes(self, name: str, app: str) -> list[tuple]:
        fact = f"app:{app}"
        if ("licenses", fact) in self.facts[name]:
            return []
        holders = [n for n, f in self.facts.items() if ("licenses", fact) in f]
        if len(holders) < company.SEATS[app]:
            return [("licenses", fact, True)]
        idle = [n for n in holders if company.IDLE_DAYS.get((n, app), 0) > IDLE_LIMIT]
        if not idle:
            raise Refused(f"All {company.SEATS[app]} {app} seats are in use and none has been idle {IDLE_LIMIT} days.")
        return [("licenses", fact, False, idle[0]), ("licenses", fact, True)]

    def app_request(self, name: str, app: str, source: str, note: str) -> dict:
        if app not in APPS:
            raise Refused(f"{app} is not in the software catalogue.")
        if company.PEOPLE[name][3] == "left":
            raise Refused(f"HR shows {name} has left.")
        try:
            changes = self.license_changes(name, app)
        except Refused as why:
            return self.escalate(name, f"{app} for {name}", source, str(why), note)
        self.requested.add((name, f"app:{app}"))
        return self.new_run("app access", f"{app} for {name}", name, changes, source, name, note)

    def escalate(self, name: str, title: str, source: str, why: str, note: str = "") -> dict:
        run = self.new_run("escalation", title, name, [], source, name, note)
        run["status"], run["handoff"] = "needs a person", why
        self.log(run["id"], f"escalated without changing anything: {why}")
        return run

    # -- execution -------------------------------------------------------------
    def _write(self, step: dict) -> None:
        """The simulated vendor API. A return means the vendor said OK, not that it happened."""
        system = step["system"]
        if system == "google" and self.faults.get("google-429", 0) > 0:
            self.faults["google-429"] -= 1
            raise VendorError("429 rate limited")
        if system == "device" and self.faults.get("device-offline", 0) > 0:
            raise VendorError("device not reachable")
        if system == "slack" and self.faults.get("slack-silent", 0) > 0:
            self.faults["slack-silent"] -= 1
            return
        facts = self.facts[step["person"]]
        (facts.add if step["present"] else facts.discard)((system, step["fact"]))

    def _read(self, step: dict) -> str:
        return "present" if (step["system"], step["fact"]) in self.facts[step["person"]] else "absent"

    def execute(self, run: dict) -> dict:
        for step in run["steps"]:
            if step["state"] == "verified":
                continue
            if step["approval"] and not run["approved_by"]:
                step["state"] = "waiting for approval"
                continue
            want = "present" if step["present"] else "absent"
            step["before"] = step["before"] or self._read(step)
            for _ in range(MAX_ATTEMPTS):
                try:
                    self._write(step)
                    reply = "OK"
                except VendorError as err:
                    reply = str(err)
                step["after"] = self._read(step)
                ok = step["after"] == want
                step["attempts"].append({"reply": reply, "read_back": step["after"], "ok": ok})
                self.log(run["id"], f"{step['label']}: reply {reply}, read back {step['after']}")
                if ok:
                    break
            step["state"] = "verified" if step["after"] == want else "failed"
            if step["state"] == "failed" and step["present"] and step["fact"] == "account":
                break  # everything later needs the account
        self._settle(run)
        return run

    def _settle(self, run: dict) -> None:
        failed = [s for s in run["steps"] if s["state"] == "failed"]
        held = [s for s in run["steps"] if s["state"] == "waiting for approval"]
        done = [s for s in run["steps"] if s["state"] == "verified"]
        run["handoff"] = ""
        if failed:
            run["status"] = "needs a person"
            first = failed[0]
            run["handoff"] = (
                f"{len(done)} of {len(run['steps'])} changes verified. Not done: "
                + "; ".join(s["label"] for s in failed)
                + f". The {first['system']} system answered '{first['attempts'][-1]['reply']}' and the change was still "
                  f"not there after {MAX_ATTEMPTS} tries. Fix the cause, then press Resume: "
                  "verified changes are not repeated.")
        elif held:
            run["status"] = "waiting for approval"
        else:
            run["status"] = "verified complete"
        self.log(run["id"], f"status: {run['status']}")

    def get(self, run_id: str) -> dict:
        for r in self.runs:
            if r["id"] == run_id:
                return r
        raise KeyError(run_id)

    def approve(self, run_id: str, approver: str) -> dict:
        run = self.get(run_id)
        if not any(s["state"] == "waiting for approval" for s in run["steps"]):
            raise Refused("Nothing in this run is waiting for approval.")
        if approver not in company.APPROVERS:
            raise Refused(f"{approver} is not an approver.")
        if approver in (run["requester"], run["person"]):
            raise Refused("You cannot approve your own access.")
        run["approved_by"] = approver
        self.log(run_id, f"approved by {approver}")
        return self.execute(run)

    def resume(self, run_id: str) -> dict:
        run = self.get(run_id)
        if not any(s["state"] == "failed" for s in run["steps"]):
            raise Refused("This run has no failed change to retry.")
        self.log(run_id, "resumed")
        return self.execute(run)

    def set_fault(self, name: str, on: bool) -> None:
        if name not in FAULTS:
            raise KeyError(name)
        self.faults[name] = {"google-429": 2, "slack-silent": 1, "device-offline": 1}[name] if on else 0

    # -- reporting -------------------------------------------------------------
    def sweep(self) -> list[dict]:
        return [{"person": n, "status": company.PEOPLE[n][3],
                 "gaps": [f"{'missing' if present else 'should not have'} {s} {f}" for s, f, present in gaps]}
                for n in company.PEOPLE if (gaps := self.diff(n))]

    def metrics(self) -> dict:
        steps = [s for r in self.runs for s in r["steps"]]
        verified = [s for s in steps if s["state"] == "verified"]
        done = [r for r in self.runs if r["status"] == "verified complete"]
        touched = [r for r in done if r["approved_by"] or any(a["event"] == "resumed" and a["run"] == r["id"]
                                                              for a in self.audit)]
        return {
            "runs": len(self.runs), "complete": len(done), "hands_off": len(done) - len(touched),
            "waiting": sum(r["status"] == "waiting for approval" for r in self.runs),
            "escalated": sum(r["status"] == "needs a person" for r in self.runs),
            "verified_changes": len(verified),
            "bad_ok_caught": sum(a["reply"] == "OK" and not a["ok"] for s in steps for a in s["attempts"]),
            "retries": sum(max(0, len(s["attempts"]) - 1) for s in steps),
            "minutes_saved": len(verified) * MINUTES_PER_STEP,
        }

    def evidence(self, run_id: str) -> dict:
        run = self.get(run_id)
        controls = {"CC6.1 logical access is restricted": True,
                    "CC6.2 access is authorised before it is granted": any(s["present"] for s in run["steps"]),
                    "CC6.3 access is changed or removed when roles change": any(not s["present"] for s in run["steps"])}
        entries = [e for e in self.audit if e["run"] == run_id]
        return {"run": run, "controls": [c for c, applies in controls.items() if applies], "audit": entries,
                "audit_chain_intact": self.audit_intact(), "chain_head": self.audit[-1]["hash"],
                "data": "invented; vendor systems are simulated"}
