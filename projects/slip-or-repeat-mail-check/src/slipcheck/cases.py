"""The practice cases: each short description becomes the same kind of input as the case on the page."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from functools import cache

from slipcheck import judge as rules

TODAY = "2026-11-16"
ME, PRIVATE = "p@brokerage.example", "p@mailbox.example"
SHARED, BOSS = "benefits-team@brokerage.example", "boss@brokerage.example"
CLIENT = "Cedar Row Veterinary Group"
FILES = {
    "renewal": {"name": "renewal.xlsx", "client": CLIENT, "people": 212, "holds": ["social security numbers"]},
    "census": {"name": "census.xlsx", "client": "Larkfield Logistics", "people": 58, "holds": ["birth dates"]},
    "claims": {"name": "claims.xlsx", "client": "Sunmill Bakery", "people": 17, "holds": ["health claim details"]},
    "payslip": {"name": "payslip.pdf", "staff_owner": ME, "people": 1, "holds": ["own pay"]},
    "blank": {"name": "blank-form.pdf", "people": 0, "holds": []},
}
CONTACT = {"renewal": "hr@cedarrow.example", "census": "benefits@larkfield.example",
           "claims": "lena.sunmill@freemail.example"}


@cache
def _text():
    return rules.data("cases.json").decode()


def load():
    return json.loads(_text())


def sha(file):
    return hashlib.sha256(file.encode()).hexdigest()


def address(kind, file):
    return {"private": PRIVATE, "stranger": "someone@elsewhere.example", "typo": "hr@cedarow.example",
            "former": f"old.{file}@former.example", "partner": "quotes@carrier.example",
            "contact": CONTACT.get(file), "free_contact": CONTACT.get(file)}[kind]


def add(bundle, item, number, account):
    file = "renewal" if item.get("file") == "renamed" else item.get("file", "renewal")
    to = [address(item.get("to", "private"), file)]
    if account != ME and item.get("to", "private") == "private":
        to = ["twin@mailbox.example"]
    hour, minute = map(int, item.get("time", "10:00").split(":"))
    local = datetime.fromisoformat(TODAY).replace(hour=hour, minute=minute, tzinfo=rules.OFFICE)
    local -= timedelta(days=item.get("ago", 0))
    actor = item.get("actor", "self")
    frm, user = {"self": (account, account), "shared": (SHARED, account), "behalf": (BOSS, account),
                 "shared_unknown": (SHARED, SHARED), "behalf_unknown": (BOSS, ""), "empty": (account, "")}[actor]
    tries = [("blocked", None), ("delivered", item.get("override"))] if item.get("retry") else \
        [(item.get("trace", "delivered"), item.get("override"))]
    for attempt, (trace, override) in enumerate(tries):
        message_id = f"<{number}.{attempt}@brokerage.example>"
        sent = (local + timedelta(minutes=5 * attempt)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S")
        for line in range(item.get("rules", 1)):
            event = {"Id": f"{message_id}/{line}", "Operation": "DlpRuleMatch", "RecordType": 13, "UserKey": "DlpAgent",
                     "UserId": user, "ExchangeMetaData": {"MessageID": message_id, "From": frm, "To": to, "CC": [],
                                                          "BCC": [], "Subject": "file", "Sent": sent}}
            if override:
                event["ExceptionInfo"] = override
            bundle["events"].append(event)
        name = "meeting-notes.xlsx" if item.get("file") == "renamed" else FILES[file]["name"]
        bundle["mail"][message_id] = {"MessageID": message_id, "Attachments": [{"name": name, "sha256": sha(file)}]}
        if trace != "none":
            status = "Delivered" if trace == "delivered" else "Failed"
            bundle["trace"].append({"MessageId": message_id, "Status": status, "Received": sent})
        about = {"about_message_id": message_id, "account": account, "date": local.date().isoformat()}
        if item.get("talk"):
            about_account = account if item["talk"] == "self" else "someone.else@brokerage.example"
            bundle["record"].append(dict(about, kind="talk", account=about_account))
        if item.get("closed_nothing"):
            bundle["record"].append(dict(about, kind="closed_nothing"))
        if override == "approved":
            bundle["record"].append(dict(about, kind="approved_override"))


def build(spec):
    person = {"name": "Alex Doe", "first": "Alex", "pronoun": "they", "role": "account manager", "manager": "Sam Roe",
              "private_address": PRIVATE}
    contacts = {}
    for file, who in CONTACT.items():
        contacts[FILES[file]["client"]] = [{"address": who, "left": None},
                                           {"address": address("former", file), "left": "2026-10-30"}]
    bundle = {
        "events": [], "trace": [], "mail": {}, "record": [], "today": TODAY,
        "staff": [dict(person, account=ME, notice_given="2026-11-09" if spec["now"].get("notice") else None),
                  dict(person, account="p2@brokerage.example", notice_given=None),
                  dict(person, account=BOSS, name="Sam Roe", first="Sam", manager=None, private_address=None,
                       notice_given=None)],
        "clients": [{"name": name, "contacts": people} for name, people in contacts.items()],
        "partners": ["quotes@carrier.example"],
        "files": {sha(file): held for file, held in FILES.items()},
    }
    add(bundle, spec["now"], 0, ME)
    for i, item in enumerate(spec.get("past", []), 1):
        add(bundle, item, i, ME)
    for i, item in enumerate(spec.get("namesake", []), 100):
        add(bundle, item, i, "p2@brokerage.example")
    return bundle


def score(window, rows=None):
    rows = rows or [{"right": s["expect"], "rule": rules.judge(build(s), window)["verdict"]} for s in load()]
    return {
        "cases": len(rows),
        "coached_not_escalated": sum(r["right"] == "repeat" and r["rule"] == "slip" for r in rows),
        "escalated_not_coached": sum(r["right"] == "slip" and r["rule"] == "repeat" for r in rows),
    }
