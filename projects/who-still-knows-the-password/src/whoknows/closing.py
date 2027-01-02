"""One visitor's copy of the clinic. Every system is a small stand-in: a change is sent, then the state is read again,
and only that second read makes the word "closed"."""
import copy
from datetime import timedelta

from . import files as clinic_files
from . import knows
from .files import at, field_of, read_csv, read_json
from .words import clock, day

OPEN, WAIT, CLOSED, UNSURE = "STILL OPEN", "waiting", "closed", "cannot tell"
AWS_REPORT_EVERY = timedelta(hours=4)
LISTS = [("Health record system", "health_record_users.csv"), ("Customer list", "customer_list_users.csv"),
         ("AI tool", "ai_tool_users.csv")]
CHOICES = ("now", "evening", "own")


class Refused(Exception):
    pass


class Office:
    def __init__(self):
        self.files = clinic_files.load()
        c = self.files.clinic
        self.now = at(c["clock"])
        self.leaves = at(f"{c['today']}T17:00:00")
        self.google = {u["primaryEmail"]: u for u in read_json("google_users.json")["users"]}
        self.slack = {u["userName"]: u for u in read_json("slack_scim_users.json")["Resources"]}
        self.aws = {r["user"]: {k: (r[k] == "true") for k in ("password_enabled", "access_key_1_active")}
                    for r in read_csv("aws_credential_report.csv")}
        self.aws_report = (at(read_json("aws_report_info.json")["generated"]), copy.deepcopy(self.aws))
        self.lists = {name: {r["user"]: r["status"] for r in read_csv(f)} for name, f in LISTS}
        self.vault_members = set(self.files.roster)
        self.laptops = {r["user"]: r for r in read_csv("laptops.csv")}
        self.sent: list[tuple] = []
        self.sent_at: dict = {}
        self.choices: dict = {}
        self.offboarded: set = set()
        self.ignore: set = set()  # systems whose stand-in accepts a change and does not apply it

    # -- sending and reading back -------------------------------------------------------------------------------
    def _send(self, system: str, key: tuple, change):
        self.sent.append(key)
        self.sent_at[key] = self.now
        if system not in self.ignore:
            change()

    def _person(self, person_id):
        person = self.files.roster.get(person_id)
        if not person or not person["last_day"]:
            raise Refused("That person is not leaving today.")
        return person

    def offboard(self, person_id: str):
        p = self._person(person_id)
        email, short = p["email"], p["email"].split("@")[0]
        self.offboarded.add(person_id)
        g = self.google.get(email)
        if g and not g["suspended"]:
            self._send("Google Workspace", ("google", email),
                       lambda: g.update(suspended=True, suspensionTime=self.now.isoformat()))
        s = self.slack.get(email)
        if s and s["active"]:
            self._send("Slack", ("slack", email), lambda: s.update(active=False))
        a = self.aws.get(short)
        if a and any(a.values()):
            self._send("AWS", ("aws", short), lambda: a.update(password_enabled=False, access_key_1_active=False))
        for name, users in self.lists.items():
            if users.get(email) == "active":
                self._send(name, (name, email), lambda users=users: users.update({email: "disabled"}))
        if person_id in self.vault_members:
            self._send("Password vault", ("vault-member", person_id), lambda: self.vault_members.discard(person_id))
        laptop = self.laptops.get(email)
        if laptop and laptop["locked"] != "true":
            self._send("Laptop", ("laptop-lock", laptop["serial"]), lambda: laptop.update(locked="true"))
            self.sent.append(("parcel-label", laptop["serial"]))

    def new_aws_report(self, generated: str):
        self.aws_report = (at(generated), copy.deepcopy(self.aws))

    # -- shared logins ------------------------------------------------------------------------------------------
    def entitled(self, person_id: str, item: dict, leaver: str) -> bool:
        return person_id != leaver and self.files.roster[person_id]["team"] == item["collection"]

    def knowers(self, item_id: str, files=None) -> list[str]:
        files = files or self.files
        return [p for p in files.roster if knows.verdict(files, p, item_id, self.now).state in ("read", "could")]

    def on_shift(self, item: dict, when, leaver: str, strictly_inside: bool = False) -> list[str]:
        """Colleagues of the login's team at work at `when`. A shift that starts or ends then is not interrupted."""
        out = []
        for s in self.files.shifts:
            start, end = at(f"{s['date']}T{s['start']}"), at(f"{s['date']}T{s['end']}")
            if end <= start:
                end += timedelta(days=1)
            inside = start < when < end if strictly_inside else start <= when < end
            if inside and s["id"] != leaver and self.files.roster[s["id"]]["team"] == item["collection"]:
                out.append(s["id"])
        return out

    def shared_verdicts(self, person_id: str):
        """Judged on the files as they were before this visitor changed anything."""
        before = clinic_files.load()
        return [(item, knows.verdict(before, person_id, item["id"], self.now)) for item in before.items]

    def options(self, person_id: str, item_id: str) -> list[dict]:
        item = self.files.item(item_id)
        evening = at(f"{self.files.clinic['today']}T{self.files.clinic['evening_shift_ends']}:00")
        vendor_days = int(field_of(item, "Vendor makes own logins in (days)", "0"))
        ready = self.now + timedelta(days=vendor_days)
        limit = self.files.clinic["close_within_hours"]
        # a new password reaches whoever can still open the login: a leaver the vault did not let go would
        still = int(person_id in self.vault_members and self.files.roster[person_id]["team"] == item["collection"])
        again = "the next leaver leaves it open again"
        out = []
        for key, label, hours, people, left, next_leaver, until in [
            ("now", "Change the password now", _hours(self.now - self.leaves),
             len(self.on_shift(item, self.now, person_id)), still, again, self.now),
            ("evening", f"Change it at {clock(evening)}, when the evening shift ends", _hours(evening - self.leaves),
             len(self.on_shift(item, evening, person_id, strictly_inside=True)), still, again, evening),
            ("own", "Give everybody an own login and switch the shared one off", _hours(ready - self.leaves), 0, 0,
             "nothing is left for the next leaver", ready),
        ]:
            fetch = "Nobody is interrupted." if not people else (
                f"{people} colleague{'s' if people > 1 else ''} on shift must fetch the new password.")
            if key == "own":
                tail = (f"Open until the vendor has made them ({vendor_days} days) unless the password is changed "
                        f"meanwhile, and {next_leaver}.")
            else:
                tail = f"People who know it and should not: {left}, and {next_leaver}."
            out.append({"id": key, "label": label, "open_hours": hours, "interrupted": people, "still_know": left,
                        "next_leaver": next_leaver, "within_limit": hours <= limit, "until": until,
                        "line": f"Open for {hours} hours. {fetch} {tail}"})
        return out

    def choose(self, person_id: str, item_id: str, choice: str):
        if person_id not in self.offboarded:
            raise Refused("Offboard first.")
        if choice not in CHOICES:
            raise Refused("That is not one of the three choices.")
        state = {i["id"]: v.state for i, v in self.shared_verdicts(person_id)}
        if state.get(item_id) not in ("read", "could", "cannot"):
            raise Refused("Nothing is open on that login.")
        if self.choices.get((person_id, item_id)) == "now":
            return
        self.choices[(person_id, item_id)] = choice
        if choice == "now":
            history = self.files.item(item_id).setdefault("passwordHistory", [])
            self._send("Vault password", ("vault-password", item_id),
                       lambda: history.append({"lastUsedDate": self.now.isoformat()}))

    # -- what the page shows ------------------------------------------------------------------------------------
    def rows(self, person_id: str) -> list[dict]:
        p = self._person(person_id)
        email, short, name = p["email"], p["email"].split("@")[0], p["name"]
        done = person_id in self.offboarded
        read = f"Read back at {clock(self.now)}"
        rows = []

        def add(system, account, shut, closed_text, open_text, source):
            word = CLOSED if done and shut else OPEN
            detail = f"{read}: {closed_text}" if word == CLOSED else open_text
            rows.append({"system": system, "account": account, "word": word, "detail": detail, "source": source,
                         "read": closed_text if word == CLOSED else ""})

        g = self.google.get(email)
        if g:
            add("Google Workspace", email, g["suspended"], "suspended.",
                f"Active, last sign-in {clock(at(g['lastLoginTime']))}.", "google_users.json")
        s = self.slack.get(email)
        if s:
            add("Slack", email, not s["active"], "the user is not active.", "Active.", "slack_scim_users.json")
        if short in self.aws:
            self._aws_row(rows, short, done)
        for system, source in LISTS:
            if email in self.lists[system]:
                add(system, email, self.lists[system][email] != "active", "disabled.", "Active.", source)
        add("Password vault", email, person_id not in self.vault_members, "removed from the vault.",
            "Member of the vault.", "vault member list, made from roster.csv")
        laptop = self.laptops.get(email)
        if laptop:
            follow = self.leaves + timedelta(days=self.files.clinic["laptop_followup_days"])
            locked = done and laptop["locked"] == "true"
            text = (f"{read}: locked. Parcel label sent, not back yet. You follow up on {day(follow)}."
                    if locked else f"Unlocked, with {name}.")
            rows.append({"system": f"Laptop {laptop['serial']}", "account": laptop["serial"],
                         "word": WAIT if locked else OPEN, "detail": text, "source": "laptops.csv",
                         "read": "locked" if locked else ""})
        for item, v in self.shared_verdicts(person_id):
            if v.state != "no":
                rows.append(self._shared_row(person_id, item, v, done))
        order = {OPEN: 0, UNSURE: 1, WAIT: 2, CLOSED: 3}
        rows.sort(key=lambda r: (order[r["word"]], "login" not in r))
        return rows

    def _aws_row(self, rows, short, done):
        generated, report = self.aws_report
        sent = self.sent_at.get(("aws", short))
        shown = report.get(short, {})
        row = {"system": "AWS", "account": short, "source": "aws_credential_report.csv", "read": ""}
        if not done:
            row.update(word=OPEN, detail="Sign-in or access key is on.")
        elif sent and generated <= sent:
            nxt = generated + AWS_REPORT_EVERY
            row.update(word=WAIT, detail=f"Switched off at {clock(sent)}. The last report is from {clock(generated)}, "
                       f"older than that, so it proves nothing: waiting for the next report, {clock(nxt)}.")
        elif any(shown.values()):
            left = "an access key is active" if shown.get("access_key_1_active") else "sign-in is on"
            row.update(word=OPEN, detail=f"The report of {clock(generated)} shows that {left}.")
        else:
            row.update(word=CLOSED, detail=f"Report of {clock(generated)}: sign-in off, access key off.",
                       read="sign-in off, key off")
        rows.append(row)

    def _shared_row(self, person_id, item, v, done):
        row = {"system": f"Shared login: {item['name']}", "account": item["login"]["username"], "login": item["id"],
               "source": "vault_logins.json", "read": "", "sentence": v.sentence, "question": v.question,
               "ask": v.ask, "evidence": [{"file": f, "line": line} for f, line in v.evidence]}
        word = UNSURE if v.state == "cannot" else OPEN
        choice = self.choices.get((person_id, item["id"]))
        detail = v.sentence
        if done and choice:
            option = next(o for o in self.options(person_id, item["id"]) if o["id"] == choice)
            until = option["until"]
            if choice == "now" and knows.password_set_at(self.files.item(item["id"])) == self.now:
                word, detail = CLOSED, f"Password changed. {read_back(self.now)}"
                row["read"] = f"new password dated {clock(self.now)}"
                row["sentence"] = f"The password {self.files.roster[person_id]['name']} knew is no longer in use."
                row["question"] = ""
                row["evidence"].append({"file": "vault_logins.json",
                                        "line": f"password set {self.now:%Y-%m-%d %H:%M}, second read"})
            elif choice == "evening":
                word, detail = WAIT, f"Planned for {clock(until)} today, by you. Open until then."
            elif choice == "own":
                word = WAIT
                detail = (f"Own logins ordered, by you. Planned for {day(until)}, {clock(until)}. "
                          "Open until then unless the password is changed meanwhile.")
            row["chosen"] = choice
        row.update(word=word, detail=detail)
        return row


def read_back(now):
    return f"Read back at {clock(now)}: the history shows the new date."


def _hours(span) -> int:
    return max(0, int(span.total_seconds() // 3600))
