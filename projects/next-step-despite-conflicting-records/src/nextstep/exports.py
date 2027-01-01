"""The three exports, laid out as rows that one SQL file can rank.

Nothing is judged here: which value is believed is decided in believed.sql alone.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

from .calls import call_key, usable

DATA = Path(__file__).resolve().parent / "data"
CALL_LOG_DELAY = dt.timedelta(hours=1)  # a recording is in the system an hour after the call

TABLES = {
    "sf_user": "Id VARCHAR, Name VARCHAR, Type VARCHAR",
    "sf_account": "Id VARCHAR, Name VARCHAR, ParentId VARCHAR, OwnerId VARCHAR, NumberOfEmployees INTEGER,"
                  " CreatedDate VARCHAR, LastModifiedById VARCHAR",
    "sf_contact": "Id VARCHAR, AccountId VARCHAR, FirstName VARCHAR, LastName VARCHAR, Title VARCHAR,"
                  " HasOptedOutOfEmail BOOLEAN, CreatedDate VARCHAR",
    "sf_lead": "Id VARCHAR, ConvertedContactId VARCHAR, IsConverted BOOLEAN, Title VARCHAR,"
               " LastModifiedDate VARCHAR",
    "sf_opportunity": "Id VARCHAR, AccountId VARCHAR, ContactId VARCHAR, StageName VARCHAR,"
                      " Follow_Up_On__c VARCHAR, CreatedDate VARCHAR, LastModifiedById VARCHAR",
    "sf_history": "object VARCHAR, RecordId VARCHAR, Field VARCHAR, NewValue VARCHAR, CreatedById VARCHAR,"
                  " CreatedDate VARCHAR",
    "hs_history": "contact_id VARCHAR, hs_id VARCHAR, property VARCHAR, value VARCHAR, ts VARCHAR,"
                  " sourceType VARCHAR, list_date VARCHAR, current BOOLEAN",
    "call_claim": "firm_id VARCHAR, fact VARCHAR, value VARCHAR, about VARCHAR, speaker VARCHAR,"
                  " affiliation VARCHAR, own BOOLEAN, quote VARCHAR, said_at VARCHAR, logged_at VARCHAR,"
                  " call_id VARCHAR",
}


def load(folder: Path = DATA) -> dict:
    out = {name: json.loads((folder / f"{name}.json").read_text()) for name in ("salesforce", "hubspot", "gong")}
    out["readings"] = json.loads((folder / "call_readings.json").read_text())
    return out


def _domain(email: str) -> str:
    return email.rsplit("@", 1)[-1].lower()


class People:
    """Which contact a name or an address on a call belongs to."""

    def __init__(self, sf: dict, hs: list[dict]):
        self.contacts = {c["Id"]: c for c in sf["Contact"]}
        self.by_email: dict[str, str] = {c["Email"].lower(): c["Id"] for c in sf["Contact"] if c.get("Email")}
        for h in hs:
            p = h["properties"]
            for address in [p.get("email"), *str(p.get("hs_additional_emails", "")).split(";")]:
                if address and p.get("salesforcecontactid"):
                    self.by_email.setdefault(address.lower(), p["salesforcecontactid"])
        self.family: dict[str, set[str]] = {}
        parents = {a["Id"]: a.get("ParentId") for a in sf["Account"]}
        for a in parents:
            self.family[a] = {a, parents[a]} - {None}
        self.accounts_by_domain: dict[str, list[dict]] = {}
        for a in sf["Account"]:
            domain = a["Website"].lower().removeprefix("www.")
            self.accounts_by_domain.setdefault(domain, []).append(a)

    def named(self, name: str, account: str) -> str | None:
        """The one contact of the firm whose first or whole name this is."""
        words = set(re.findall(r"\w+", name.lower()))
        here = [c for c in self.contacts.values() if c["AccountId"] in self.family.get(account, ())]
        hits = [c for c in here if {c["FirstName"].lower(), c["LastName"].lower()} <= words]
        hits = hits or [c for c in here if c["FirstName"].lower() in words or c["LastName"].lower() in words]
        return hits[0]["Id"] if len(hits) == 1 else None


def _call_rows(data: dict, people: People) -> list[dict]:
    sf = data["salesforce"]
    deciders = {o["ContactId"] for o in sf["Opportunity"]}
    deciders |= {h["properties"].get("salesforcecontactid") for h in data["hubspot"]["results"]
                 if "hs_buying_role" in h["properties"]}
    transcripts = {t["callId"]: t["transcript"] for t in data["gong"]["callTranscripts"]}
    rows = []
    for call in data["gong"]["calls"]:
        meta, transcript = call["metaData"], transcripts.get(call["metaData"]["id"], [])
        reading = data["readings"].get(call_key(call, transcript), [])
        statements = [s for s in (usable(s, call, transcript) for s in reading) if s]
        if not statements:
            continue
        others = [p for p in call["parties"] if p["affiliation"] != "Internal"]
        known = [people.by_email[p["emailAddress"].lower()] for p in others
                 if p["emailAddress"].lower() in people.by_email]
        if known:
            account, unassigned = people.contacts[known[0]]["AccountId"], []
        else:
            here = people.accounts_by_domain.get(_domain(others[0]["emailAddress"]), [])
            unrelated = [a for a in here if not a.get("ParentId")]
            account = unrelated[0]["Id"] if len(unrelated) == 1 else None
            unassigned = [a["Id"] for a in unrelated] if len(unrelated) > 1 else []
        said_at = dt.datetime.strptime(meta["started"], "%Y-%m-%dT%H:%M:%SZ")
        logged = (said_at + CALL_LOG_DELAY).strftime("%Y-%m-%dT%H:%M:%SZ")

        def row(firm, fact, value, about, s, own, meta=meta, logged=logged):
            rows.append({"firm_id": firm, "fact": fact, "value": value, "about": about,
                         "speaker": s["party"]["name"], "affiliation": s["party"]["affiliation"], "own": own,
                         "quote": s["quote"], "said_at": meta["started"], "logged_at": logged, "call_id": meta["id"]})

        for firm in unassigned:
            row(firm, "which_firm", meta["id"], "", statements[0], False)
        if account is None:
            continue
        for s in statements:
            speaker = people.by_email.get(s["party"]["emailAddress"].lower(), "")
            kind = s["kind"]
            if kind == "handover":
                target = people.named(s.get("name") or "", account)
                if target:
                    row(account, "contact", target, "", s, speaker in deciders)
            elif kind == "self_decides" and speaker:
                row(account, "contact", speaker, "", s, True)
            elif kind in ("no_mail", "mail_again") and speaker:
                row(account, "no_mail", "yes" if kind == "no_mail" else "no", speaker, s, True)
            elif kind == "question":
                answered = s.get("answered")
                row(account, "question", "none" if answered else s["quote"], speaker, s, True)
            elif kind == "wait_until" and re.fullmatch(r"\d{4}-\d\d-\d\d", s.get("date") or ""):
                row(account, "wait_until", s["date"], speaker, s, True)
            elif kind == "lost":
                row(account, "deal", "over", "", s, True)
            elif kind in ("group_buys", "plant_buys"):
                row(account, "buys", kind.split("_")[0], "", s, True)
            elif kind == "wants_written":
                row(account, "channel", "mail", speaker, s, True)
    return rows


def rows(data: dict) -> dict[str, list[dict]]:
    sf, hs = data["salesforce"], data["hubspot"]["results"]
    out = {"sf_user": sf["User"], "sf_account": sf["Account"], "sf_contact": sf["Contact"], "sf_lead": sf["Lead"],
           "sf_opportunity": sf["Opportunity"]}
    out["sf_history"] = [
        {**h, "object": "Contact", "RecordId": h["ContactId"], "NewValue": str(h["NewValue"])}
        for h in sf["ContactHistory"]
    ] + [{**h, "object": "Opportunity", "RecordId": h["OpportunityId"], "NewValue": str(h["NewValue"])}
         for h in sf["OpportunityFieldHistory"]]
    history = []
    for h in hs:
        for prop, entries in h.get("propertiesWithHistory", {}).items():
            newest = max(e["timestamp"] for e in entries)
            for e in entries:
                listed = re.search(r"\d{4}-\d\d-\d\d", e.get("sourceLabel", ""))
                history.append({"contact_id": h["properties"].get("salesforcecontactid"), "hs_id": h["id"],
                                "property": prop, "value": e["value"], "ts": e["timestamp"],
                                "sourceType": e["sourceType"], "list_date": listed and listed.group(),
                                "current": e["timestamp"] == newest})
    out["hs_history"] = history
    out["call_claim"] = _call_rows(data, People(sf, hs))
    return out
