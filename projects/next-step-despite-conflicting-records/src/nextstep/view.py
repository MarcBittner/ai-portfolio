"""Puts a ranked set of claims into words a seller reads. No value is chosen here."""

from __future__ import annotations

import datetime as dt
import hashlib
import json

from . import DUE
from .rules import TABLE, Decision, believed, decide, refused_mail

PRODUCT = "Linewright Planner"
SYSTEM_NAME = {"salesforce": "Salesforce", "hubspot": "HubSpot", "call": "the call"}


def day(value: str | dt.date | None, weekday: bool = False) -> str:
    if not value:
        return ""
    d = value if isinstance(value, dt.date) else dt.date.fromisoformat(value[:10])
    return (f"{d:%A}, " if weekday else "") + f"{d:%B} {d.day}" + (f", {d.year}" if d.year != 2026 else "")


class Firm:
    def __init__(self, data: dict, firm_id: str):
        sf = data["salesforce"]
        accounts = {a["Id"]: a for a in sf["Account"]}
        self.id, self.account = firm_id, accounts[firm_id]
        self.name = self.account["Name"]
        self.parent = accounts.get(self.account.get("ParentId"))
        users = {u["Id"]: u["Name"] for u in sf["User"]}
        self.parent_owner = users.get(self.parent["OwnerId"]) if self.parent else None
        domain = self.account["Website"]
        self.sisters = [a["Name"] for a in sf["Account"]
                        if a["Website"] == domain and not a.get("ParentId") and not self.parent]
        self.people = {c["Id"]: f"{c['FirstName']} {c['LastName']}" for c in sf["Contact"]}
        family = {firm_id, self.account.get("ParentId")}
        deal = next((o for o in sf["Opportunity"] if o["AccountId"] in family), None)
        self.amount = deal["Amount"] if deal else None
        # Who wrote the values a draft quotes outside the ranked claims, and when.
        self.priced = (users.get(deal["LastModifiedById"], ""), day(deal["CreatedDate"])) if deal else ("", "")
        self.made = (users.get(self.account["LastModifiedById"], ""), day(self.account["CreatedDate"]))
        self.parent_made = (users.get(self.parent["LastModifiedById"], ""), day(self.parent["CreatedDate"])) \
            if self.parent else ("", "")

    def value(self, claim: dict) -> str:
        """The claim's value as words."""
        fact, value = claim["fact"], claim["value"]
        if fact == "contact":
            return self.people.get(value, "somebody unknown")
        if fact == "wait_until":
            return f"come back on {day(value)}"
        if fact == "deal":
            return "the deal is over" if value == "over" else "the deal is open"
        if fact == "buys":
            return "the parent company buys" if value == "group" else "this site buys"
        if fact == "no_mail":
            return "no mail" if value == "yes" else "mail allowed"
        if fact == "channel":
            return "prefers mail" if value == "mail" else "prefers phone"
        if fact == "employees":
            return f"{int(value):,} employees"
        if fact == "question":
            return "answered" if value == "none" else f"asked “{value}”"
        if fact == "which_firm":
            return f"“{claim['quote']}”, from somebody in neither system"
        return value


LABEL = {"contact": "Who decides", "wait_until": "When to come back", "deal": "Deal", "buys": "Who buys",
         "no_mail": "Mail", "channel": "Preferred way", "employees": "Size", "question": "Their question",
         "title": "Job title", "which_firm": "Which firm"}


def record(firm: Firm, claim: dict) -> dict:
    """Where a value comes from, with no internal id in it."""
    about = firm.people.get(claim["about"]) if claim["fact"] in ("no_mail", "title") else None
    return {"fact": LABEL[claim["fact"]] + (f" ({about})" if about else ""), "value": firm.value(claim),
            "system": "Gong call" if claim["system"] == "call" else SYSTEM_NAME[claim["system"]],
            "field": claim["field"], "who": claim["who"], "entered": day(claim["entered"]),
            "true_as_of": day(claim["true_as_of"]) or "nobody says", "quote": claim["quote"],
            "rank": claim["rank"]}


def system_lines(firm: Firm, claims: list[dict]) -> list[dict]:
    """One short line per system: what it holds now, the points of disagreement first."""
    held = {}
    for c in claims:
        if c["current"] and c["fact"] not in ("title", "employees"):
            key = (c["system"], c["fact"])
            if key not in held or c["entered"] > held[key]["entered"]:
                held[key] = c
    said = {f: {c["value"] for (_, g), c in held.items() if g == f} for _, f in held}
    order = ["which_firm", "no_mail", "question", "buys", "contact", "wait_until", "deal", "channel"]
    lines = []
    for system, label in (("salesforce", "Salesforce"), ("hubspot", "HubSpot"), ("call", "Last calls")):
        mine = sorted((c for (s, _), c in held.items() if s == system),
                      key=lambda c: (len(said[c["fact"]]) < 2, order.index(c["fact"])))
        parts = []
        for c in mine:
            if c["fact"] == "no_mail" and len(said["no_mail"]) < 2:
                continue
            if c["fact"] == "deal" and len(said["deal"]) < 2:
                continue
            text = firm.value(c)
            if c["fact"] == "contact":
                text = f"{text} decides what to buy"
            if c["system"] == "call" and c["quote"] and c["fact"] != "which_firm":
                text = f"{c['who']} on {day(c['true_as_of'])}: “{c['quote']}”"
            if c["system"] == "hubspot" and c["source"] == "import":
                text += f" (list loaded {day(c['entered'])})"
            parts.append(text)
            if len(parts) == (1 if system == "call" else 2):
                break
        if firm.parent and system == "salesforce":
            size = firm.account["NumberOfEmployees"]
            parts.append(f"{size:,} people here, {firm.parent['NumberOfEmployees']:,} at the parent")
        lines.append({"system": label, "says": "; ".join(parts) or "nothing"})
    return lines


def disagreements(firm: Firm, claims: list[dict], setting: str) -> list[str]:
    out = []
    top = believed(claims)
    for fact in ("contact", "buys", "wait_until", "deal"):
        winner = top.get((fact, ""))
        if not winner:
            continue
        says = {}
        for c in claims:
            if c["fact"] == fact and c["current"]:
                if c["system"] not in says or c["entered"] > says[c["system"]]["entered"]:
                    says[c["system"]] = c
        if len({c["value"] for c in claims if c["fact"] == fact and c["current"]}) < 2:
            continue
        listed = ", ".join(
            f"{SYSTEM_NAME[s]} says {firm.value(says[s])}" for s in ("salesforce", "hubspot", "call") if s in says)
        if setting == "salesforce" and winner["system"] == "salesforce":
            why = "Salesforce, because it is not empty"
        elif setting == "latest":
            why = f"{SYSTEM_NAME[winner['system']]}, because it was entered last, on {day(winner['entered'])}"
        elif setting == "salesforce":
            why = f"{SYSTEM_NAME[winner['system']]}, because Salesforce is empty"
        elif winner["unsettled"]:
            why = "neither yet, because a colleague typed something else after the proof"
        elif winner["system"] == "call":
            why = f"the call, because {winner['who']} said it" + (" about their own role" if winner["proof"] == 1
                                                                   and fact == "contact" else "")
        else:
            why = f"{SYSTEM_NAME[winner['system']]}, because {winner['who']} is the best proof there is"
        out.append(f"{listed[0].upper()}{listed[1:]}. Believed: {why}.")
    refused = refused_mail(claims)
    for person in sorted(refused):
        if any(c["fact"] == "no_mail" and c["about"] == person and c["value"] == "no" and c["current"]
               for c in claims):
            out.append(f"One system says {firm.people[person]} may get mail; another holds a no. Believed under "
                       "every choice: the no, until the same person says yes again.")
    return out


def _former(firm: Firm, claims: list[dict], contact: str) -> dict | None:
    """Somebody who said on a call that the chosen person has taken over from them."""
    for c in claims:
        if c["fact"] == "contact" and c["system"] == "call" and c["value"] == contact and c["proof"] == 1 \
                and c["who"] and firm.people.get(contact) != c["who"]:
            return c
    return None


def sentence(firm: Firm, claims: list[dict], d: Decision) -> str:
    top = believed(claims)
    name = firm.people.get(d.person, "")
    friday = day(DUE, weekday=True)
    if d.step in ("call", "mail"):
        verb = "Call" if d.step == "call" else "Write to"
        text = f"{verb} {name} by {friday}."
        former = _former(firm, claims, d.person)
        if d.person in refused_mail(claims):
            text = f"{verb} {name} by {friday}; send no mail, because {name} asked for none."
        elif former and top[("contact", "")]["value"] == d.person:
            text = (f"{verb} {name} by {friday}; do not send the price to {former['who']}, who said on "
                    f"{day(former['true_as_of'])} that {name} has taken this over.")
        return text
    if d.step == "answer":
        return f"Answer {name} first: “{top[('question', '')]['value']}” has no answer yet."
    if d.step == "wait":
        return f"Wait until {day(d.until)}, then call {name}. That is the day named."
    if d.step == "pass":
        return f"Pass {firm.name} to {firm.parent_owner}, who owns {firm.parent['Name']}: that company buys."
    if d.step == "close":
        source = top[("deal", "")]
        speaker = source["who"] if source["system"] == "call" else SYSTEM_NAME[source["system"]]
        return f"Close the deal with {firm.name}: {speaker} says it is over."
    reasons = {
        0: f"a recent call may be about {' or '.join(firm.sisters)}; nobody has said which",
        1: "somebody on a call is not identified",
        2: "a colleague typed something after the best proof that says otherwise",
        5: "no system says who decides",
    }
    return f"Ask a person before anyone contacts {firm.name}: {reasons[d.rule]}."


def version(claims: list[dict]) -> str:
    held = sorted((c["fact"], c["value"], c["about"], c["system"], c["entered"]) for c in claims)
    return hashlib.sha256(json.dumps(held).encode()).hexdigest()[:12]


def draft_facts(firm: Firm, claims: list[dict], d: Decision) -> list[dict]:
    """The believed facts a draft may use, each with the record behind it."""
    top = believed(claims)
    out = []

    def add(key, text, claim=None, source=None):
        out.append({"key": key, "text": text, "record": record(firm, claim) if claim else source})

    ours = {"system": "This demo", "fact": "", "value": "", "field": "fixed for the demo", "who": "made up",
            "entered": "", "true_as_of": "", "quote": ""}
    add("today", "Monday, December 14", source={**ours, "fact": "Today", "value": "Monday, December 14"})
    add("firm", firm.name, source={**ours, "system": "Salesforce", "fact": "Firm", "value": firm.name,
                                   "field": "Account.Name", "who": firm.made[0], "entered": firm.made[1]})
    person = d.person
    contact = top.get(("contact", ""))
    if person:
        source = contact if contact and contact["value"] == person else None
        if d.step == "answer":
            source = top[("question", "")]
        add("person", firm.people[person], source or contact)
        title = top.get(("title", person))
        if title:
            add("title", title["value"], title)
    if d.step in ("call", "mail", "answer"):
        add("due", day(DUE, weekday=True), source={**ours, "fact": "Due", "value": day(DUE, weekday=True)})
        add("product", PRODUCT, source={**ours, "fact": "Product", "value": PRODUCT})
    if d.step in ("call", "mail") and firm.amount:
        add("price", f"{firm.amount:,} dollars a year",
            source={**ours, "system": "Salesforce", "fact": "Price on file", "value": f"{firm.amount:,} dollars",
                    "field": "Opportunity.Amount", "who": firm.priced[0], "entered": firm.priced[1]})
    if contact and contact["system"] == "call" and person == contact["value"]:
        add("call", f"{day(contact['true_as_of'])}", contact)
        add("quote", contact["quote"], contact)
        add("speaker", contact["who"], contact)
    if d.step == "answer":
        add("question", top[("question", "")]["value"], top[("question", "")])
    if d.step == "wait":
        add("until", day(d.until), top[("wait_until", "")])
    if d.step == "pass":
        add("parent", firm.parent["Name"], top[("buys", "")])
        add("owner", firm.parent_owner, source={**ours, "system": "Salesforce", "fact": "Owner",
                                                "value": firm.parent_owner, "field": "Account.OwnerId",
                                                "who": firm.parent_made[0], "entered": firm.parent_made[1]})
        add("quote", top[("buys", "")]["quote"], top[("buys", "")]) if top[("buys", "")]["quote"] else None
    if d.step == "close":
        add("quote", top[("deal", "")]["quote"], top[("deal", "")]) if top[("deal", "")]["quote"] else None
    if d.step == "ask":
        for c in claims:
            if c["fact"] == "which_firm" or not c["known_speaker"]:
                add("quote", c["quote"], c)
                break
        for name in firm.sisters if d.rule == 0 else []:
            add("sister", name, source={**ours, "system": "Salesforce", "fact": "Firm on the same web domain",
                                        "value": name, "field": "Account.Website", "who": firm.made[0],
                                        "entered": firm.made[1]})
        if d.rule == 2:
            for fact in d.used[1:]:
                winner = top[(fact, "")]
                add("proof", f"{winner['who']} said on {day(winner['true_as_of'])}: {winner['quote']}", winner)
                typed = next(c for c in claims if c["fact"] == fact and c["proof"] == 3
                             and c["value"] != winner["value"])
                add("typed", f"{typed['who']} later typed into {SYSTEM_NAME[typed['system']]}, on "
                             f"{day(typed['true_as_of'])}: {firm.value(typed)} decides", typed)
    return [f for f in out if f["text"]]


def proposal(firm: Firm, claims: list[dict], setting: str) -> dict:
    d = decide(claims)
    return {
        "firm": firm.name, "setting": setting, "step": d.step, "person": firm.people.get(d.person),
        "until": d.until, "sentence": sentence(firm, claims, d), "rule": TABLE[d.rule][0], "why": TABLE[d.rule][2],
        "disagreements": disagreements(firm, claims, setting), "facts": draft_facts(firm, claims, d),
        "mail_allowed": bool(d.person) and d.person not in refused_mail(claims), "version": version(claims),
    }
