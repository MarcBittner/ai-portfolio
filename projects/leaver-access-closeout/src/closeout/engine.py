"""Offboarding rules. Nothing counts as removed until the system it lives in says so on a second read."""
from datetime import UTC, date, datetime, timedelta

from .apps import App, TimedOut

LEAVER = "E-1042"
ASSET_TAG = "LT-0387"
EVIDENCE_LIMIT = 200  # one visitor must not be able to fill the memory
STAFF = {"E-1007": "Content lead", "E-1015": "Social producer", "E-1023": "Operations manager"}


STILL_OPEN = {"open": "not removed", "unknown": "timed out, state unknown", "refused": "needs a new owner",
              "failed": "still listed"}


class Refused(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


def last_friday(today: date) -> date:
    """The last Friday at least two days ago, so that the Saturday after it has passed too."""
    back = (today.weekday() - 4) % 7
    return today - timedelta(days=back if back >= 2 else back + 7)


def day(d: date) -> str:
    return f"{d:%a} {d.day} {d:%b}"


class Case:
    def __init__(self, today: date | None = None):
        today = today or date.today()
        left = last_friday(today)
        self.ticket = "OFF-231"
        self.person = {"id": LEAVER, "role": "Community lead", "last_day": day(left)}
        self.sso_disabled = f"{day(left)}, 17:02 UTC"
        self.late_use = f"Code host token used {day(left + timedelta(days=1))}, 23:14 UTC, after the last day."
        self.today = today
        self.closed = False
        self.evidence: list[dict] = []
        self.follow_ups: list[dict] = []
        self.laptop = {"asset_tag": ASSET_TAG, "locked": False, "returned": False}
        self.apps = {
            "mail": App(["signed-in mail app on own phone"]),
            "chat": App(["signed-in phone app", "desktop session"]),
            "code": App(["member login", "personal access token"], survives_removal=("personal access token",)),
            "design": App(["local password login"]),
            "social": App(["local password login"], owners=(LEAVER,)),
            "cloud": App(["access key"], timeouts=1),
            "vault": App(["vault login with offline copy"]),
        }
        rows = [
            ("mail", "Mail and documents", "A session already open on a phone keeps working."),
            ("chat", "Team chat", "Open sessions stay signed in until revoked."),
            ("code", "Code host", "Personal access tokens do not use single sign-on."),
            ("design", "Design tool", "Has its own password, outside single sign-on."),
            ("social", "Social publishing", "Own password, and the only owner of 3 brand accounts."),
            ("cloud", "Cloud console", "Access keys keep working with single sign-on off."),
            ("vault", "Password vault", "Holds shared passwords this person could read."),
        ]
        self.accounts = {key: {"key": key, "name": name, "why": why, "status": "open",
                               "open": list(self.apps[key].credentials)} for key, name, why in rows}
        self.secrets = [{"name": n, "rotated": False}
                        for n in ("Stream ingest key", "Office Wi-Fi password", "Social backup codes")]
        self._log("Single sign-on", "disable", "done before this ticket", f"Disabled {self.sso_disabled}.")

    def _log(self, item: str, action: str, result: str, proof: str) -> None:
        self.evidence.append({"time": datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S"), "item": item,
                              "action": action, "result": result, "proof": proof, "by": "IT admin"})

    def _must_be_open(self) -> None:
        if self.closed:
            raise Refused(409, "This ticket is closed. Reset sample data to start again.")
        if len(self.evidence) >= EVIDENCE_LIMIT - len(self.accounts) - 3:
            raise Refused(409, "This sample ticket has reached its limit of evidence rows. Press Reset sample data.")

    def _must_exist(self, key: str) -> None:
        if key not in self.accounts:
            raise Refused(404, "This ticket has no such account.")

    def ways_in(self) -> int:
        return (sum(a["status"] != "verified" for a in self.accounts.values())
                + sum(not s["rotated"] for s in self.secrets))

    def remove(self, key: str) -> str:
        self._must_be_open()
        self._must_exist(key)
        account, app = self.accounts[key], self.apps[key]
        name = account["name"]
        if account["status"] == "verified":
            return f"{name} was already verified removed."
        try:
            found = app.read()
            if app.owners == [LEAVER]:
                account.update(status="refused", open=found)
                self._log(name, "remove", "refused", f"{LEAVER} is the only owner. No change made.")
                raise Refused(409, f"{name}: {LEAVER} is the only owner. Removing them would orphan the brand "
                                   "accounts and scheduled posts. Name a new owner first.")
            before = f"Found: {', '.join(found) or 'nothing'}."
            app.remove()
            left = app.read()
            note = f"{before} Removed."
            if left:
                note = (f"{before} Member removed, but the read-back still showed: {', '.join(left)}. "
                        "Revoked.")
                for credential in left:
                    app.revoke(credential)
                left = app.read()
        except TimedOut:
            account["status"] = "unknown"
            self._log(name, "remove", "timed out", "No answer. Access is treated as still open.")
            raise
        if left:
            account.update(status="failed", open=left)
            self._log(name, "remove", "failed", f"Read-back still shows: {', '.join(left)}.")
            raise Refused(409, f"{name} answered, but still lists: {', '.join(left)}. Not counted as removed.")
        account.update(status="verified", open=[])
        self._log(name, "remove", "verified removed", f"{note} Read-back shows no login, session or token.")
        return f"{name}: verified removed."

    def run(self) -> str:
        self._must_be_open()
        for key, account in self.accounts.items():
            if account["status"] != "verified":
                try:
                    self.remove(key)
                except (Refused, TimedOut):
                    pass  # recorded on the account; one stubborn app must not stop the others
        lock = not self.laptop["locked"] and not self.laptop["returned"]
        if lock:
            self.laptop["locked"] = True
            self._log(f"Laptop {ASSET_TAG}", "lock", "lock sent", "Device management accepted the lock command.")
        done = sum(a["status"] == "verified" for a in self.accounts.values())
        left = [f"{a['name']} ({STILL_OPEN[a['status']]})" for a in self.accounts.values() if a["status"] != "verified"]
        return (f"{done} of {len(self.accounts)} accounts verified removed." + (" Laptop lock sent." if lock else "")
                + (f" Still open: {', '.join(left)}." if left else ""))

    def transfer(self, key: str, new_owner: str) -> str:
        self._must_be_open()
        self._must_exist(key)
        app, account = self.apps[key], self.accounts[key]
        if app.owners != [LEAVER]:
            raise Refused(409, f"{account['name']} does not need a new owner.")
        if new_owner not in STAFF:
            raise Refused(422, "The new owner must be a current employee other than the person leaving.")
        app.owners = [new_owner]
        self._log(account["name"], "transfer ownership", "done", f"Owner is now {new_owner} ({STAFF[new_owner]}).")
        self.remove(key)
        return f"{account['name']}: {new_owner} is the owner now, and {LEAVER} is verified removed."

    def rotate_secrets(self) -> str:
        self._must_be_open()
        if self.accounts["vault"]["status"] != "verified":
            raise Refused(409, "Remove the password vault first. Otherwise they can read the new values.")
        pending = [s for s in self.secrets if not s["rotated"]]
        for secret in pending:
            secret["rotated"] = True
            self._log(secret["name"], "rotate", "rotated", "New value saved in the vault after their access ended.")
        return f"{len(pending)} shared secrets rotated."

    def blockers(self) -> list[str]:
        return ([f"{a['name']}: {STILL_OPEN[a['status']]}" for a in self.accounts.values() if a["status"] != "verified"]
                + [f"{s['name']}: not rotated" for s in self.secrets if not s["rotated"]]
                + ([] if self.laptop["locked"] or self.laptop["returned"]
                   else [f"Laptop {ASSET_TAG}: lock not sent. Run offboarding sends it"]))

    def close(self) -> str:
        self._must_be_open()
        blockers = self.blockers()
        if blockers:
            raise Refused(409, "Cannot close. " + "; ".join(blockers) + ".")
        if not self.laptop["returned"]:
            self._follow_up("laptop", f"Recover laptop {ASSET_TAG} (lock sent).", 5)
        self._follow_up("late-use", f"{self.late_use} Review with engineering what it did.", 1)
        self.closed = True
        self._log(f"Ticket {self.ticket}", "close", "closed", "Accounts verified removed, shared secrets rotated.")
        count = len(self.follow_ups)
        return f"Ticket closed. {count} follow-up{'s stay' if count > 1 else ' stays'} open, listed near the top."

    def _follow_up(self, key: str, text: str, days: int) -> None:
        due = self.today
        while days:
            due += timedelta(days=1)
            days -= due.weekday() < 5
        self.follow_ups.append({"key": key, "text": text, "due": day(due), "open": True})
        self._log(f"Follow-up: {key.replace('-', ' ')}", "open", "open", f"{text} Due {day(due)}.")

    def receive_laptop(self, tag: str) -> str:
        if self.laptop["returned"]:
            raise Refused(409, "The laptop is already checked in.")
        if not tag.strip():
            raise Refused(422, "Type the asset tag from the return slip first.")
        if tag.strip().upper() != ASSET_TAG:
            raise Refused(422, f"That asset tag is not assigned to {LEAVER}. Check the return slip.")
        self.laptop["returned"] = True
        for item in self.follow_ups:
            if item["key"] == "laptop":
                item["open"] = False
        self._log(f"Laptop {ASSET_TAG}", "check in", "received", "Asset tag matched the inventory record.")
        return f"Laptop {ASSET_TAG} checked in."

    def view(self) -> dict:
        return {"ticket": self.ticket, "person": self.person, "sso_disabled": self.sso_disabled,
                "late_use": self.late_use, "closed": self.closed,
                "ready": not self.closed and not self.blockers(), "ways_in": self.ways_in(),
                "open_accounts": sum(a["status"] != "verified" for a in self.accounts.values()),
                "open_secrets": sum(not s["rotated"] for s in self.secrets),
                "accounts": list(self.accounts.values()), "secrets": self.secrets, "laptop": self.laptop,
                "follow_ups": self.follow_ups, "evidence": self.evidence,
                "owners": [{"id": i, "role": r} for i, r in STAFF.items()]}
