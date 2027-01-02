"""The access review as one CSV: the review itself, not a log of clicks."""
import csv
import io

from . import files as clinic_files
from . import knows
from .closing import OPEN, UNSURE, Office
from .files import field_of
from .words import clock

COLUMNS = ["system", "account", "account owner", "status on the roster", "decision", "note", "who decided", "when",
           "proof", "people who knew it"]
SOURCES = ["roster.csv", "vault_events.json", "vault_logins.json", "reviews/2026-04-01.json",
           "reviews/2026-07-01.json", "reviews/2026-10-01.json", "google_users.json", "slack_scim_users.json",
           "aws_credential_report.csv", "health_record_users.csv", "customer_list_users.csv", "ai_tool_users.csv",
           "laptops.csv", "shifts.csv"]
NOT_CHECKED = ("apps outside these files; passwords saved in a browser or written down; open sessions; "
               "no vendor is connected")
DECIDER = "IT and security operations"


class Incomplete(Exception):
    pass


def rows(office: Office, person_id: str) -> list[dict]:
    if person_id not in office.offboarded:
        raise Incomplete("Offboard first.")
    person = office.files.roster[person_id]
    when = f"{office.now:%Y-%m-%d %H:%M}"
    shown = office.rows(person_id)
    out = []
    for r in shown:
        if "login" in r:
            continue
        note = f"Offboarding task for {person['name']}: {r['detail']}"
        second = f"second read: {r['read']}" if r["read"] else "no second read yet"
        stamp = office.aws_report[0] if r["system"] == "AWS" else office.now
        out.append({"system": r["system"], "account": r["account"], "account owner": person["name"],
                    "status on the roster": f"leaving, last day {office.leaves:%Y-%m-%d}", "decision": "remove",
                    "note": note, "who decided": DECIDER, "when": when,
                    "proof": f"{r['source']}, {stamp:%Y-%m-%d %H:%M}, {second}", "people who knew it": ""})
    open_rows = {r["login"]: r for r in shown if "login" in r}
    for item in office.files.items:
        r = open_rows.get(item["id"])
        choice = office.choices.get((person_id, item["id"]))
        if r and not choice and r["word"] in (OPEN, UNSURE):
            raise Incomplete(f"No decision yet on the {item['name'].lower()}. Choose how to close it.")
        before = clinic_files.load()
        people = []
        for p in office.knowers(item["id"], before):
            mark = "" if office.entitled(p, item, person_id) else " (no right to it)"
            people.append(before.roster[p]["name"] + mark)
        people += [f"{before.roster[p]['name']} (cannot tell)" for p in before.roster
                   if knows.verdict(before, p, item["id"], office.now).state == "cannot"]
        decision, note, second = "keep", "", "no second read needed"
        if r:
            decision = "change"
            if choice == "now":
                note = f"Password changed at {clock(office.now)}."
                second = f"second read: {r['read']}"
            else:
                note = f"{r['detail']} The change is not yet done."
                second = "no second read yet"
            if r.get("question"):
                note += f" Ask {r['ask']}: {r['question']}"
        owner_id = field_of(item, "Account owner")
        out.append({"system": f"Shared login: {item['name']}", "account": item["login"]["username"],
                    "account owner": office.files.roster[owner_id]["name"], "status on the roster": "owner on staff",
                    "decision": decision, "note": note, "who decided": DECIDER, "when": when,
                    "proof": f"vault_logins.json, {when}, {second}", "people who knew it": "; ".join(people)})
    return out


def to_csv(office: Office, table: list[dict]) -> str:
    for r in table:
        if r["decision"] != "keep" and not r["note"].strip():
            raise Incomplete(f"{r['system']}: a removal or change needs a note or a task.")
        if not r["account owner"] or r["decision"] not in ("keep", "remove", "change"):
            raise Incomplete(f"{r['system']}: every account needs an owner and a decision.")
    head = [f"# Access review, day {office.now:%Y-%m-%d}, {clock(office.now)}. Made-up clinic and people.",
            f"# Not checked: {NOT_CHECKED}.",
            f"# {sum('no second read yet' in r['proof'] for r in table)} rows still wait for their second read."]
    head += [f"# Source {name} SHA-256 {clinic_files.sha256(name)}" for name in SOURCES]
    out = io.StringIO()
    writer = csv.DictWriter(out, COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(table)
    return "\n".join(head) + "\n" + out.getvalue()


def build(office: Office, person_id: str) -> str:
    return to_csv(office, rows(office, person_id))
