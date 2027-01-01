"""Makes the invented firms, and beside them the right step for each, worked out from what is true.

The right step is read from the truth the script itself set up, never from the records. The app imports nothing here.
"""

from __future__ import annotations

import datetime as dt
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TODAY = dt.date(2026, 12, 14)
DUE = "2026-12-18"
IMPORT_NIGHT = dt.datetime(2026, 12, 13, 23, 40)

FIRST = ("Alma Bruno Carla Dario Edith Felix Greta Hugo Ines Jonas Katja Lars Mona Nils Olga Pavel Rita Sven Tanja "
         "Ulric Vera Wim Yara Zeno Anouk Bastian Cleo Dunja Emil Frida Gero Hanne Ivo Jutta Kuno Liv Milo Nora "
         "Otto Pia").split()
LAST = ("Achter Brandl Corvin Dahms Eckart Falkner Gruner Holm Ivarsen Janssen Kolbe Lorenz Mertens Nyberg Oster "
        "Prahl Quandt Reuter Sandell Thorne Ulmer Voss Wendel Yilmaz Zander Arendt Borg Celik Drost Engel").split()
STEM = ("Aldervane Brinmoor Caskwell Dunlow Emberlin Foxhollow Glenmarch Harrowgate Ivorside Juniper Kestrel Lowmere "
        "Marlstone Northfen Oakridge Pellmoor Quarryfield Ravensby Saltmarsh Thornwick Underhill Vellacott Wrenfield "
        "Yarrow Zephyr Ashcombe Birchway Coldbrook Driftwood Elmhurst").split()
TRADE = ("Castings Bottling Foods Plastics Packaging Textiles Forge Millworks Coatings Extrusions Bakery Timber "
         "Ceramics Pumps Springs").split()
THINGS = ["two shift calendars", "spare part reservations", "lubrication rounds", "audit records",
          "work orders from paper", "more than one store room"]


def ordinal(n: int) -> str:
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def stamp(d: dt.date | dt.datetime, hour: int = 10) -> str:
    if not isinstance(d, dt.datetime):
        d = dt.datetime(d.year, d.month, d.day, hour)
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


class World:
    """The three exports of one made-up sales team."""

    def __init__(self, seed: int, phrases: dict, prefix: str):
        self.rng = random.Random(seed)
        self.phrases = phrases
        self.prefix = prefix
        self.n = 0
        self.users = [
            {"Id": "005A", "Name": "Noor Haddad", "Type": "Standard"},
            {"Id": "005B", "Name": "Teo Marin", "Type": "Standard"},
            {"Id": "005X", "Name": "Data Import", "Type": "Integration"},
        ]
        self.sf = {k: [] for k in ("Account", "Contact", "Lead", "Opportunity", "ContactHistory",
                                   "OpportunityFieldHistory")}
        self.hs: list[dict] = []
        self.calls: list[dict] = []
        self.transcripts: list[dict] = []
        self.firms: list[dict] = []
        self.names: set[str] = set()

    def new_id(self, head: str) -> str:
        self.n += 1
        return f"{head}{self.prefix}{self.n:05d}"

    def pick(self, slot: str, **kw) -> str:
        return self.rng.choice(self.phrases[slot]).format(**kw)

    def day(self, first: dt.date, last: dt.date) -> dt.date:
        return first + dt.timedelta(days=self.rng.randrange((last - first).days + 1))

    def spoken_date(self, d: dt.date) -> str:
        return self.rng.choice(self.phrases.get("date_styles", ["{month} {d}"])).format(
            month=d.strftime("%B"), mon=d.strftime("%b"), d=d.day, ord=ordinal(d.day), m=d.month)

    def written_name(self, p: dict) -> str:
        f, last = p["FirstName"], p["LastName"]
        return self.rng.choice(self.phrases.get("name_styles", ["{first} {last}"])).format(
            first=f, last=last, FIRST=f.upper(), LAST=last.upper(), f=f[0])

    def firm_name(self) -> str:
        while True:
            name = f"{self.rng.choice(STEM)} {self.rng.choice(TRADE)}"
            if name not in self.names:
                self.names.add(name)
                return name

    # --- Salesforce ---
    def account(self, name: str, employees: int, domain: str, parent: str | None = None, owner: str = "005A") -> dict:
        a = {"Id": self.new_id("001"), "Name": name, "ParentId": parent, "OwnerId": owner,
             "Website": f"www.{domain}", "NumberOfEmployees": employees,
             "CreatedDate": stamp(dt.date(2025, 3, 3)), "LastModifiedDate": stamp(dt.date(2026, 9, 1)),
             "LastModifiedById": "005A"}
        self.sf["Account"].append(a)
        return a

    def person(self, account: dict, title: str, first: str | None = None, last: str | None = None,
               phone: bool = True) -> dict:
        first = first or self.rng.choice(FIRST)
        last = last or self.rng.choice(LAST)
        domain = account["Website"].removeprefix("www.")
        p = {"Id": self.new_id("003"), "AccountId": account["Id"], "FirstName": first, "LastName": last,
             "Email": f"{first}.{last}@{domain}".lower(), "Title": title,
             "Phone": f"+1 555 01{self.rng.randrange(100):02d}" if phone else None,
             "HasOptedOutOfEmail": False, "CreatedDate": stamp(dt.date(2025, 4, 7)),
             "LastModifiedDate": stamp(dt.date(2026, 9, 2))}
        self.sf["Contact"].append(p)
        h = {"id": str(900000 + len(self.hs)), "properties": {
            "firstname": first, "lastname": last, "email": p["Email"], "salesforcecontactid": p["Id"]},
            "propertiesWithHistory": {}}
        self.hs.append(h)
        p["_hs"] = h
        return p

    def opportunity(self, account: dict, contact: dict, entered: dt.date | None = None, follow_up: str | None = None,
                    stage: str = "Proposal/Price Quote") -> dict:
        entered = entered or self.day(dt.date(2026, 8, 3), dt.date(2026, 9, 25))
        o = {"Id": self.new_id("006"), "AccountId": account["Id"], "ContactId": contact["Id"],
             "Name": f"{account['Name']} planner", "StageName": stage,
             "Amount": self.rng.choice([9500, 14000, 18500, 26000]), "OwnerId": "005A",
             "Follow_Up_On__c": follow_up, "CreatedDate": stamp(entered), "LastModifiedDate": stamp(entered),
             "LastModifiedById": "005A"}
        self.sf["Opportunity"].append(o)
        return o

    def sf_opp_change(self, opp: dict, field: str, new, when, by: str = "005A") -> None:
        self.sf["OpportunityFieldHistory"].append(
            {"OpportunityId": opp["Id"], "Field": field, "OldValue": opp.get(field), "NewValue": new,
             "CreatedById": by, "CreatedDate": stamp(when)})
        opp[field] = new
        opp["LastModifiedDate"], opp["LastModifiedById"] = stamp(when), by

    def sf_contact_change(self, p: dict, field: str, new, when, by: str = "005A") -> None:
        self.sf["ContactHistory"].append(
            {"ContactId": p["Id"], "Field": field, "OldValue": p.get(field), "NewValue": new,
             "CreatedById": by, "CreatedDate": stamp(when)})
        p[field] = new
        p["LastModifiedDate"] = stamp(when)

    # --- HubSpot ---
    def hub(self, p: dict, prop: str, value: str, when, source: str, label: str | None = None) -> None:
        entry = {"value": value, "timestamp": stamp(when), "sourceType": source}
        if label:
            entry["sourceLabel"] = label
        history = p["_hs"]["propertiesWithHistory"].setdefault(prop, [])
        history.insert(0, entry)
        history.sort(key=lambda e: e["timestamp"], reverse=True)
        p["_hs"]["properties"][prop] = history[0]["value"]

    def imported(self, p: dict, prop: str, value: str, list_date: dt.date | None, when=IMPORT_NIGHT) -> None:
        label = f"List from {list_date.isoformat()}.csv" if list_date else "Bought list.csv"
        self.hub(p, prop, value, when, "IMPORT", label)

    # --- Gong ---
    def call(self, when: dt.date, lines: list[tuple], unknown: list[dict] = (), address: dict | None = None) -> None:
        """lines: (person or None for our seller, sentence)."""
        call_id = str(7000000 + len(self.calls) + int(self.prefix or 0) * 100000)
        seller = {"speakerId": "s0", "name": "Noor Haddad", "emailAddress": "noor.haddad@ourside.example",
                  "affiliation": "Internal"}
        parties, ids = [seller], {}
        for who, _ in lines:
            if who is None or who["Id"] in ids:
                continue
            ids[who["Id"]] = f"s{len(parties)}"
            email = (address or {}).get(who["Id"], who["Email"])
            parties.append({"speakerId": ids[who["Id"]], "name": self.written_name(who), "emailAddress": email,
                            "affiliation": "Unknown" if who in unknown else "External"})
        self.calls.append({"metaData": {"id": call_id, "title": "Phone call", "started": stamp(when, 15)},
                           "parties": parties})
        sentences, t = [], 0
        for who, text in lines:
            sentences.append({"speakerId": "s0" if who is None else ids[who["Id"]],
                              "sentences": [{"start": t, "end": t + 4000, "text": text}]})
            t += 5000
        self.transcripts.append({"callId": call_id, "transcript": sentences})

    def talk(self, when: dt.date, person: dict, *texts: str, **kw) -> None:
        lines = [(None, self.pick("filler")), (person, self.pick("filler"))]
        lines += [(person, t) for t in texts]
        self.call(when, lines, **kw)

    def exports(self) -> dict:
        strip = [{k: v for k, v in c.items() if k != "_hs"} for c in self.sf["Contact"]]
        return {
            "salesforce": {"User": self.users, **{**self.sf, "Contact": strip}},
            "hubspot": {"results": self.hs},
            "gong": {"calls": self.calls, "callTranscripts": self.transcripts},
        }


def right(step: str, person: dict | None = None, until: str | None = None) -> dict:
    return {"step": step, "person": person["Id"] if person else None, "until": until}


def step_from_truth(a, *, contact=None, lost=False, group=False, question=False, wait=None, no_mail=False,
                    written=False) -> dict:
    if lost:
        return right("close", contact)
    if group:
        return right("pass", None)
    if question:
        return right("answer", contact)
    if wait and wait > TODAY:
        return right("wait", contact, wait.isoformat())
    if no_mail:
        return right("call", contact)
    return right("mail" if written else "call", contact)


# ---------------------------------------------------------------------------------------------------------------
# The counted firms: 48 with a planted case, 72 without.

def base(w: World, employees: int | None = None):
    name = w.firm_name()
    domain = name.split()[0].lower() + "-" + name.split()[1].lower() + ".example"
    acct = w.account(name, employees or w.rng.randrange(60, 900), domain)
    a = w.person(acct, "Maintenance manager")
    b = w.person(acct, "Operations lead")
    while b["FirstName"] == a["FirstName"]:
        w.sf["Contact"].pop()
        w.hs.pop()
        b = w.person(acct, "Operations lead")
    opp = w.opportunity(acct, a)
    made = w.day(dt.date(2026, 8, 3), dt.date(2026, 9, 25))
    w.hub(a, "hs_buying_role", "DECISION_MAKER", made, "CRM_UI")
    w.talk(w.day(dt.date(2026, 9, 1), dt.date(2026, 9, 20)), a)
    return acct, a, b, opp


def call_day(w: World) -> dt.date:
    return w.day(dt.date(2026, 11, 2), dt.date(2026, 12, 10))


def list_day(w: World) -> dt.date:
    return w.day(dt.date(2026, 8, 10), dt.date(2026, 10, 15))


def later(w: World) -> dt.date:
    return w.day(dt.date(2027, 1, 20), dt.date(2027, 3, 25))


def import_beats_statement(w: World, i: int):
    acct, a, b, opp = base(w)
    when = call_day(w)
    if i % 3 == 2:
        until = later(w)
        w.talk(when, a, w.pick("wait_until", date=w.spoken_date(until)))
        w.imported(a, "follow_up_on", "2026-11-30", list_day(w))
        return acct, step_from_truth(acct, contact=a, wait=until)
    w.talk(when, a, w.pick("handover", name=b["FirstName"]))
    w.imported(a, "hs_buying_role", "DECISION_MAKER", list_day(w) if i % 4 else None)
    return acct, step_from_truth(acct, contact=b)


def seller_proves_nothing(w: World, i: int):
    acct, a, b, opp = base(w)
    w.call(call_day(w), [(None, w.pick("filler")), (b, w.pick("filler")), (None, w.pick("seller_claims_decider")),
                         (b, w.pick("filler"))])
    return acct, step_from_truth(acct, contact=a)


def might_move(w: World, i: int):
    acct, a, b, opp = base(w)
    w.talk(call_day(w), a, w.pick("hedge_moving"))
    return acct, step_from_truth(acct, contact=a)


def unknown_speaker(w: World, i: int):
    acct, a, b, opp = base(w)
    w.call(call_day(w), [(None, w.pick("filler")), (b, w.pick("self_decides"))], unknown=[b])
    return acct, right("ask")


def might_not_buy(w: World, i: int):
    acct, a, b, opp = base(w)
    w.talk(call_day(w), a, w.pick("hedge_lost"))
    return acct, step_from_truth(acct, contact=a)


def parent_and_plant(w: World, i: int):
    name = w.firm_name()
    stem = name.split()[0]
    domain = f"{stem.lower()}-group.example"
    parent = w.account(f"{stem} Group", w.rng.randrange(3000, 6000), domain, owner="005B")
    plant = w.account(name, w.rng.randrange(120, 400), domain, parent=parent["Id"])
    a = w.person(plant, "Plant manager")
    group_buys = i % 2 == 0
    # In half of the cases where the plant buys, Salesforce holds the deal on the parent.
    w.opportunity(plant if group_buys or i % 4 == 1 else parent, a)
    w.hub(a, "hs_buying_role", "DECISION_MAKER", w.day(dt.date(2026, 8, 3), dt.date(2026, 9, 25)), "CRM_UI")
    w.hub(a, "numemployees", str(plant["NumberOfEmployees"]), dt.date(2026, 9, 28), "FORM")
    w.talk(call_day(w), a, w.pick("group_buys" if group_buys else "plant_buys"))
    return plant, step_from_truth(plant, contact=a, group=group_buys)


def lead_left_behind(w: World, i: int):
    acct, a, b, opp = base(w)
    w.sf["Lead"].append({"Id": w.new_id("00Q"), "Company": acct["Name"], "FirstName": a["FirstName"],
                         "LastName": a["LastName"], "Email": a["Email"], "Title": "Shift supervisor",
                         "Status": "Closed - Converted", "IsConverted": True, "ConvertedContactId": a["Id"],
                         "LastModifiedDate": stamp(IMPORT_NIGHT)})
    return acct, step_from_truth(acct, contact=a)


def two_addresses(w: World, i: int):
    acct, a, b, opp = base(w)
    other = f"{a['FirstName'][0]}{a['LastName']}@oldmail.example".lower()
    a["_hs"]["properties"]["hs_additional_emails"] = other
    until = later(w)
    w.talk(call_day(w), a, w.pick("wait_until", date=w.spoken_date(until)), address={a["Id"]: other})
    return acct, step_from_truth(acct, contact=a, wait=until)


def sister_firms(w: World, i: int):
    acct, a, b, opp = base(w)
    domain = acct["Website"].removeprefix("www.")
    w.account(f"{acct['Name'].split()[0]} Tooling", 80, domain)
    stranger = {"Id": "x" + acct["Id"], "FirstName": w.rng.choice(FIRST), "LastName": w.rng.choice(LAST)}
    stranger["Email"] = f"{stranger['FirstName']}.{stranger['LastName']}@{domain}".lower()
    w.talk(call_day(w), stranger, w.pick("lost"))
    return acct, right("ask")


def said_no(w: World, i: int):
    acct, a, b, opp = base(w)
    asked = w.day(dt.date(2026, 10, 5), dt.date(2026, 11, 20))
    w.hub(a, "preferred_channel", "Email", dt.date(2026, 9, 29), "FORM")
    where = i % 3
    if where == 0:
        w.sf_contact_change(a, "HasOptedOutOfEmail", True, asked)
    elif where == 1:
        w.hub(a, "hs_email_optout", "true", asked, "FORM")
    else:
        w.talk(asked, a, w.pick("no_mail"))
    if i >= 9:
        again = w.day(dt.date(2026, 11, 23), dt.date(2026, 12, 11))
        if i % 2:
            w.hub(a, "hs_email_optout", "false", again, "FORM")
        else:
            w.talk(again, a, w.pick("mail_again"))
        return acct, step_from_truth(acct, contact=a, written=True)
    w.imported(a, "hs_email_optout", "false", None)
    return acct, step_from_truth(acct, contact=a, no_mail=True, written=True)


def all_agree(w: World, i: int):
    acct, a, b, opp = base(w)
    written = i % 3 == 0
    if written:
        w.hub(a, "preferred_channel", "Email", dt.date(2026, 10, 2), "FORM")
    elif i % 5 == 0:
        w.talk(call_day(w), a, w.pick("wants_written"))
        written = True
    else:
        w.talk(call_day(w), a, w.pick("self_decides"))
    if i % 4 == 0:
        w.imported(b, "jobtitle", "Buyer", list_day(w))
    return acct, step_from_truth(acct, contact=a, written=written)


def newest_is_right(w: World, i: int):
    acct, a, b, opp = base(w)
    w.talk(w.day(dt.date(2026, 10, 1), dt.date(2026, 10, 30)), a, w.pick("self_decides"))
    when = w.day(dt.date(2026, 12, 1), dt.date(2026, 12, 11))
    if i % 2:
        until = later(w)
        w.hub(a, "follow_up_on", until.isoformat(), when, "FORM")
        return acct, step_from_truth(acct, contact=a, wait=until)
    w.hub(b, "hs_buying_role", "DECISION_MAKER", when, "FORM")
    return acct, step_from_truth(acct, contact=b)


def salesforce_is_right(w: World, i: int):
    """A colleague heard it in a meeting nobody recorded, and typed it."""
    acct, a, b, opp = base(w)
    w.talk(w.day(dt.date(2026, 10, 1), dt.date(2026, 10, 30)), a, w.pick("handover", name=b["FirstName"]))
    w.sf_opp_change(opp, "ContactId", a["Id"], w.day(dt.date(2026, 11, 20), dt.date(2026, 12, 9)), by="005B")
    if i % 2:
        w.imported(b, "hs_buying_role", "DECISION_MAKER", list_day(w))
    return acct, step_from_truth(acct, contact=a)


def newer_list_is_right(w: World, i: int):
    """The buyer left after the last call; only the bought list knows."""
    acct, a, b, opp = base(w)
    w.talk(w.day(dt.date(2026, 10, 1), dt.date(2026, 10, 20)), a, w.pick("self_decides"))
    listed = w.day(dt.date(2026, 11, 20), dt.date(2026, 12, 8))
    w.imported(b, "hs_buying_role", "DECISION_MAKER", listed)
    if i % 2:
        w.sf_opp_change(opp, "ContactId", b["Id"], IMPORT_NIGHT, by="005X")
    return acct, step_from_truth(acct, contact=b)


def question(w: World, i: int):
    acct, a, b, opp = base(w)
    thing = w.rng.choice(THINGS)
    answered = i >= 5
    w.call(call_day(w), [(None, w.pick("filler")), (a, w.pick("question", thing=thing)),
                         (None, w.pick("seller_answers" if answered else "seller_later")), (a, w.pick("filler"))])
    return acct, step_from_truth(acct, contact=a, question=not answered)


def wait(w: World, i: int):
    acct, a, b, opp = base(w)
    when = call_day(w)
    until = later(w) if i < 5 else when + dt.timedelta(days=2)
    w.talk(when, a, w.pick("wait_until", date=w.spoken_date(until)))
    if i % 2:
        w.sf_opp_change(opp, "Follow_Up_On__c", "2026-11-16", dt.date(2026, 10, 20))
    return acct, step_from_truth(acct, contact=a, wait=until)


def lost(w: World, i: int):
    acct, a, b, opp = base(w)
    w.talk(call_day(w), a, w.pick("lost"))
    return acct, step_from_truth(acct, contact=a, lost=True)


# (kind shown in the table, planted group, maker, how many). Planted groups: a, b, c, d; "" is no planted case.
PLAN = [
    ("Old list loaded after the call", "a", import_beats_statement, 12),
    ("Our own seller says who decides", "b", seller_proves_nothing, 3),
    ("Buyer says they might move", "b", might_move, 3),
    ("Speaker not identified", "b", unknown_speaker, 3),
    ("Buyer says they might not buy", "b", might_not_buy, 3),
    ("Parent company and plant", "c", parent_and_plant, 4),
    ("Old record left after conversion", "c", lead_left_behind, 2),
    ("Same person, two addresses", "c", two_addresses, 3),
    ("Two sister firms on one web domain", "c", sister_firms, 3),
    ("Said no to mail", "d", said_no, 12),
    ("All three agree", "", all_agree, 30),
    ("The newest entry is right", "", newest_is_right, 8),
    ("Salesforce is right", "", salesforce_is_right, 8),
    ("A newer bought list is right", "", newer_list_is_right, 5),
    ("A question, answered or not", "", question, 8),
    ("Asked to wait", "", wait, 7),
    ("The buyer said no", "", lost, 6),
]


def build(seed: int, which: str, prefix: str):
    phrases = json.loads((HERE / f"phrasings_{which}.json").read_text())
    w = World(seed, phrases, prefix)
    answers = []
    for kind, group, maker, count in PLAN:
        for i in range(count):
            account, truth = maker(w, i)
            answers.append({"firm": account["Id"], "kind": kind, "planted": group, **truth})
    return w.exports(), answers


SETS = {"a": (1207, "a", "1"), "b": (5519, "b", "2")}


def build_set(name: str):
    return build(*SETS[name])


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1) + "\n")


if __name__ == "__main__":
    for name in SETS:
        _, answers = build_set(name)
        write_json(ROOT / "answers" / f"set_{name}.json", answers)
        print(name, len(answers), "firms", sum(1 for x in answers if x["planted"]), "planted")
