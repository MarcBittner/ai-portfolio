"""The incident: what is approved, what was sent, and what a read-back says is really gone."""
import hashlib
from datetime import UTC, datetime

from .evidence import ACCOUNT, EVENTS, INCIDENT, footholds, suspicious_sessions
from .tenant import Tenant, Timeout

MAX_AUDIT = 300  # the sample is public: one visitor must not be able to fill the memory


class Refused(Exception):
    pass


class Desk:
    def __init__(self, tenant=None):
        self.tenant = tenant or Tenant()
        self.stage = "new"
        self.held, self.approved, self.status, self.audit = [], [], {}, []
        self.permits, self.sent = {}, set()
        self.summary = self.report = None
        self.log("Detection", f"Fired: session {suspicious_sessions(EVENTS)[0]['session']} on a second device")

    def log(self, who, what):
        self.audit.append({"n": len(self.audit) + 1, "at": datetime.now(UTC).strftime("%H:%M:%SZ"), "who": who, "what": what})

    def need(self, *stages):
        if len(self.audit) >= MAX_AUDIT:
            raise Refused("The audit trail of this sample is full. Press Reset sample data.")
        if self.stage not in stages:
            raise Refused({"new": "This incident is back at the start. Press Investigate.",
                           "investigated": "Already investigated. Next: approve the actions.",
                           "approved": "The approved actions have not run yet. Press Run containment.",
                           "ran": "These actions have already run. Press Check live state and retry.",
                           "closed": "This incident is closed. Press Reset sample data to start again."}[self.stage])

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
        fresh = [a for a in chosen if a not in self.sent]
        if not fresh:
            raise Refused("Those actions have already run. Press Check live state and retry.")
        # A step that was sent stays approved: a later approval can add to it, not take it back.
        self.approved = [h["id"] for h in self.held if h["id"] in fresh or h["id"] in self.sent]
        self.permits = {h["id"]: (h["id"], h["target"]) for h in self.held if h["id"] in self.approved}
        self.stage = "approved"
        self.log("Responder", f"Approved from plan {digest}: {', '.join(fresh)}")

    def send(self, h):
        permit = self.permits.get(h["id"])
        try:
            self.tenant.write(h["id"], h["target"], permit)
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
        # Only steps never sent before. One that was sent without a clear result is read first, in check_and_retry.
        todo = [h for h in self.held if h["id"] in self.approved and h["id"] not in self.sent]
        self.sent.update(h["id"] for h in todo)
        return [h["id"] for h in todo if not self.send(h)]

    def check_and_retry(self):
        """Read every item; resend once only an approved one that is still there; read again.
        Returns approved actions that are still not confirmed."""
        self.need("ran")
        for h in self.held:
            there = self.tenant.present(h["id"], h["target"])
            if there and h["id"] in self.approved:
                self.log("Read-back", f"{h['id']} on {h['target']}: not done yet, sending it again")
                self.send(h)
                there = self.tenant.present(h["id"], h["target"])
            self.status[h["id"]] = "there" if there else "verified"
            self.log("Read-back", f"{h['id']} on {h['target']}: " + ("not done yet" if there else "confirmed done"))
        return [a for a in self.approved if self.status.get(a) != "verified"]

    def close(self):
        self.need("new", "investigated", "approved", "ran")
        if self.stage == "new":
            raise Refused("Cannot close: nobody has investigated this alert. Press Investigate.")
        still = [h for h in self.held if self.status.get(h["id"]) != "verified"]
        if still:
            names = "; ".join(h["holds"][0].lower() + h["holds"][1:] for h in still)
            self.log("Desk", f"Refused to close: {len(still)} of {len(self.held)} not confirmed")
            raise Refused(f"Cannot close. Not yet confirmed gone: {names}.")
        self.stage = "closed"
        self.log("Responder", "Closed the incident")
        self.report = self.write_up()

    def write_up(self):
        by_id = {e["id"]: e for e in EVENTS}
        files = next(e for e in EVENTS if e["source"] == "Files")
        rule = next(e for e in EVENTS if e["kind"] == "rule")
        cause = ("Likely cause: a browser extension on the managed Mac could read the session cookie. "
                 "The same session was then used from another machine.")
        lines = [f"{INCIDENT}: stolen session for {ACCOUNT}", "", cause,
                 "", "Removed, each confirmed by reading the system after the change:"]
        lines += [f"- {h['holds']} ({h['target']}). Evidence {h['event']} at {by_id[h['event']]['time']}"
                  for h in self.held]
        lines += ["", "Still open for people:",
                  f"- {files['what']} ({files['id']}). Send to privacy review.",
                  f"- Mail may have been forwarded since {rule['time']}. Check the mail logs.",
                  "- Find out how the extension got onto the Mac, and search the other Macs for it.",
                  "- Allow only listed browser extensions, and accept sessions only from managed devices."]
        return "\n".join(lines)
