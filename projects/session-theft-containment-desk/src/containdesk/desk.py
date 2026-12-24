"""The incident: what is approved, what was sent, and what a read-back says is really gone."""
import hashlib

from .evidence import ACCOUNT, EVENTS, INCIDENT, footholds, suspicious_sessions
from .tenant import Tenant, Timeout


class Refused(Exception):
    pass


class Desk:
    def __init__(self, tenant=None):
        self.tenant = tenant or Tenant()
        self.stage = "new"
        self.held, self.approved, self.status, self.audit = [], [], {}, []
        self.summary = self.report = None
        self.log("Detection", f"Fired: session {suspicious_sessions(EVENTS)[0]['session']} on two devices")

    def log(self, who, what):
        self.audit.append({"n": len(self.audit) + 1, "who": who, "what": what})

    def need(self, *stages):
        if self.stage not in stages:
            raise Refused({"new": "Investigate first.", "investigated": "Nothing is approved yet.",
                           "approved": "The approved actions have not run yet.",
                           "ran": "The containment has already run.",
                           "closed": "This incident is closed. Reset the sample data."}[self.stage])

    def investigate(self, summary=None):
        self.need("new")
        self.held = footholds(EVENTS)
        self.summary = summary
        self.stage = "investigated"
        self.log("Investigator (read only)", f"Read {len(EVENTS)} events, found {len(self.held)} footholds")

    def plan(self):
        return self.held

    def digest(self):
        text = "|".join(f"{h['id']}:{h['target']}" for h in self.held)
        return hashlib.sha256(text.encode()).hexdigest()[:12]

    def approve(self, actions, digest):
        self.need("investigated", "approved", "ran")
        if digest != self.digest():
            raise Refused("The plan changed since you read it. Read it again, then approve.")
        chosen = [h["id"] for h in self.held if h["id"] in actions]
        if not chosen:
            raise Refused("Select at least one action to approve.")
        self.approved, self.stage = chosen, "approved"
        self.log("Responder", f"Approved plan {digest}: {', '.join(chosen)}")

    def send(self, h):
        try:
            self.tenant.write(h["id"], h["target"], permit=(h["id"], h["target"]))
        except Timeout:
            self.status[h["id"]] = "unknown"
            self.log(h["system"], f"{h['id']} on {h['target']}: timed out, result unknown")
            return False
        self.status[h["id"]] = "sent"
        self.log(h["system"], f"{h['id']} on {h['target']}: accepted")
        return True

    def run(self):
        """Returns the actions whose reply never came."""
        self.need("approved")
        self.stage = "ran"
        todo = [h for h in self.held if h["id"] in self.approved and self.status.get(h["id"]) != "verified"]
        return [h["id"] for h in todo if not self.send(h)]

    def check_and_retry(self):
        """Read every item; resend once only an approved one that is still there; read again.
        Returns approved actions that are still not confirmed."""
        self.need("ran")
        for h in self.held:
            there = self.tenant.present(h["id"], h["target"])
            if there and h["id"] in self.approved:
                self.log("Read-back", f"{h['target']} is still there, sending {h['id']} again")
                self.send(h)
                there = self.tenant.present(h["id"], h["target"])
            if there:
                self.log("Read-back", f"{h['target']} is still there")
            else:
                self.status[h["id"]] = "verified"
                self.log("Read-back", f"{h['target']} is gone")
        return [a for a in self.approved if self.status.get(a) != "verified"]

    def close(self):
        self.need("new", "investigated", "approved", "ran")
        if self.stage == "new":
            raise Refused("Cannot close: nobody has investigated this alert.")
        still = [h for h in self.held if self.status.get(h["id"]) != "verified"]
        if still:
            names = "; ".join(h["holds"][0].lower() + h["holds"][1:] for h in still)
            raise Refused(f"Cannot close. Not yet confirmed gone: {names}.")
        self.stage = "closed"
        self.log("Responder", "Closed the incident")
        self.report = self.write_up()

    def write_up(self):
        by_id = {e["id"]: e for e in EVENTS}
        lines = [f"{INCIDENT}: stolen session token for {ACCOUNT}", "",
                 "Cause: sign-in through a look-alike page, then the session was replayed from another device.",
                 "", "Contained, each confirmed gone by reading the system after the change:"]
        lines += [f"- {h['do']} ({h['target']}), evidence {h['event']} at {by_id[h['event']]['time']}"
                  for h in self.held]
        lines += ["", "Still open for people:",
                  "- 38 patient scheduling files were downloaded (e8). Send to privacy review.",
                  "- Mail may have been forwarded between 09:19 and containment. Check the mail logs.",
                  "- Move this group to phishing-resistant sign-in."]
        return "\n".join(lines)
