"""Made-up season files and the right answers, written from the same plan.

Usage: python tools/make_data.py <seed> <folder>

The answers come from what this script decided, never from the counting code.
Person names, addresses and license numbers are invented; no register gives out this number form.
"""

import csv
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

SAIL = date(2026, 11, 16)
EXPORT = date(2027, 1, 3)
OPENS = date(2026, 1, 5)
TOTAL = 240
STEPS = 5

WORDS = {
    "US": ["New", "Interview invite sent", "Interview complete", "License verified",
           "References received", "Cleared to serve"],
    "UK": ["Application received", "Invited", "Interviewed", "Registration checked",
           "References complete", "Ready to join"],
    # The Dutch office records license and references with one word, so it appears twice.
    "NL": ["Aangemeld", "Uitgenodigd", "Gesprek gehad", "Dossier compleet",
           "Dossier compleet", "Klaar voor vertrek"],
}
WITHDRAWN = {"US": "Withdrawn", "UK": "Withdrawn", "NL": "Teruggetrokken"}
LATER = {"US": "Available later", "UK": "Later dates", "NL": "Later beschikbaar"}
UNKNOWN = {"US": "Pending - see note", "UK": "On hold", "NL": "In de wacht"}
LENGTHS = {
    "US": [(3, 10), (8, 24), (22, 55), (1, 3), (3, 14)],
    "UK": [(3, 12), (8, 24), (30, 60), (24, 42), (3, 14)],
    "NL": [(2, 8), (7, 18), (28, 55), (0, 0), (3, 14)],
}
# People with one application each: (outcome, step, US, UK, NL).
QUOTA = [
    ("ready", 5, 26, 20, 13),
    ("gave_up", 1, 1, 1, 0),
    ("gave_up", 2, 3, 2, 1),
    ("gave_up", 3, 13, 8, 6),
    ("gave_up", 4, 1, 3, 0),
    ("gave_up", 5, 1, 0, 0),
    ("waiting", 1, 2, 1, 1),
    ("waiting", 2, 16, 12, 7),
    ("waiting", 3, 3, 2, 2),
    ("waiting", 4, 1, 7, 0),
    ("waiting", 5, 0, 1, 0),
    ("silent", 2, 2, 1, 1),
    ("silent", 3, 1, 1, 0),
    ("later", 5, 18, 12, 8),
]
# Share of the waiting whose open check was finished after the ship had sailed.
FINISHES_LATE = 0.7

FIRST = ["Abigail", "Aisha", "Amber", "Anouk", "Bethany", "Bram", "Caitlin", "Carmen", "Chloe", "Daan",
         "Dana", "Deborah", "Eline", "Emeka", "Emily", "Farah", "Femke", "Grace", "Hannah", "Imani",
         "Isla", "Jasmine", "Jonas", "Julia", "Keisha", "Kirsten", "Lars", "Lauren", "Leah", "Lotte",
         "Lucia", "Maartje", "Marcus", "Megan", "Mei", "Nadia", "Naomi", "Niamh", "Nina", "Noor",
         "Olivia", "Priya", "Rachel", "Rosa", "Ruth", "Sanne", "Sofia", "Tamsin", "Tessa", "Thomas",
         "Valerie", "Yara", "Yusuf", "Zoe"]
LAST = ["Abbott", "Adeyemi", "Bakker", "Barnes", "Bos", "Brooks", "Carter", "Chen", "Clarke", "Dekker",
        "Dijkstra", "Donovan", "Ellis", "Evans", "Flores", "Foster", "Garcia", "Gill", "Hart", "Hayes",
        "Hendriks", "Hughes", "Iqbal", "Jansen", "Jensen", "Khan", "Kowalski", "Kuiper", "Lawson", "Lee",
        "Lopez", "Maas", "Marsh", "Meijer", "Mensah", "Mills", "Moreno", "Mulder", "Nash", "Nolan",
        "Owens", "Patel", "Price", "Quinn", "Reid", "Rossi", "Sharma", "Smit", "Stone", "Tanaka",
        "Visser", "Vos", "Walsh", "Ward", "Webb", "Young"]
STATES = ["TX", "OH", "FL", "WA", "NC"]
COUNTRY = {"US": "United States", "UK": "United Kingdom", "NL": "Netherlands"}


class Season:
    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.contacts, self.apps, self.history, self.answers, self.confirmed = [], [], [], [], []
        self.used_names = set()
        self.serial = 0

    def number(self):
        self.serial += 1
        return self.serial

    def someone(self, office):
        """A new person with details nobody else has."""
        rng = self.rng
        while True:
            first, last = rng.choice(FIRST), rng.choice(LAST)
            if (first, last) not in self.used_names:
                break
        self.used_names.add((first, last))
        n = self.number()
        born = date(1966, 1, 1) + timedelta(days=rng.randrange(13000))
        phone = {"US": f"+1 555 01{n % 100:02d} {n:04d}", "UK": f"+44 7700 9{n:05d}",
                 "NL": f"+31 6 000{n:05d}"}[office]
        return {"first": first, "last": last, "born": born, "phone": phone,
                "email": f"{first}.{last}{n}@example.org".lower(),
                "register": f"US-{rng.choice(STATES)}" if office == "US" else office,
                "license": f"DEMO-{n:05d}"}

    def timeline(self, office, outcome, step):
        """Dates on which the five steps ended, and what else happened, consistent with the outcome."""
        rng = self.rng
        length = [rng.randint(*r) for r in LENGTHS[office]]
        events = {"length": length, "gave_up": None, "later": None, "ends": [None] * STEPS}
        done = STEPS if outcome == "ready" else step - 1
        before = sum(length[:done])
        last_end = None
        if outcome == "ready":
            start = OPENS + timedelta(days=rng.randint(0, (SAIL - OPENS).days - before))
        elif outcome == "later":
            answered = rng.randint(1, 6)
            start = OPENS + timedelta(days=rng.randint(0, max(0, (SAIL - OPENS).days - before - answered)))
            events["later"] = min(SAIL, start + timedelta(days=before + answered))
        elif outcome == "gave_up":
            low, high = [(5, 20), (10, 30), (25, 75), (12, 35), (5, 20)][step - 1]
            waited = rng.randint(low, high)
            earliest = OPENS + timedelta(days=before + waited)
            gave = earliest + timedelta(days=rng.randint(0, max(0, (SAIL - earliest).days - 1)))
            events["gave_up"] = gave
            start = gave - timedelta(days=before + waited)
        elif outcome == "silent":
            last_end = SAIL - timedelta(days=rng.randint(66, 140))
            start = max(OPENS, last_end - timedelta(days=before))
        else:  # waiting
            low, high = LENGTHS[office][step - 1]
            late = rng.random() < FINISHES_LATE and high > 2
            if late:
                over = rng.randint(1, min(24, high - 1))
                length[step - 1] = max(length[step - 1], over + 1)
                last_end = SAIL + timedelta(days=over - length[step - 1])
                finish = SAIL + timedelta(days=over)
                events["ends"][step - 1] = finish
                for k in range(step, STEPS):
                    finish += timedelta(days=length[k])
                    if finish <= EXPORT:
                        events["ends"][k] = finish
            else:
                last_end = SAIL - timedelta(days=rng.randint(1, min(30, max(2, high - 1))))
            start = max(OPENS, last_end - timedelta(days=before))
        day = start
        for k in range(done):
            day = min(day + timedelta(days=length[k]), SAIL)
            events["ends"][k] = day
        events["start"] = start
        return events

    def heard(self, outcome, events):
        rng = self.rng
        if outcome == "silent":
            last = max([events["start"]] + [e for e in events["ends"] if e])
            return min(last + timedelta(days=rng.randint(0, 4)), SAIL - timedelta(days=61))
        if outcome == "gave_up":
            return events["gave_up"]
        return SAIL - timedelta(days=rng.randint(0, 45))

    def application(self, office, person, who, outcome, step, counted=True, events=None, **change):
        """One record: a contact, an application, its status history and the right answer."""
        shown = dict(person, **change)
        events = events or self.timeline(office, outcome, step)
        n = self.number()
        contact, app = f"C{n:05d}", f"A{n:05d}"
        born = shown["born"].strftime("%m/%d/%Y" if office == "US" else "%d/%m/%Y")
        self.contacts.append({"Id": contact, "FirstName": shown["first"], "LastName": shown["last"],
                              "Email": shown["email"], "Phone": shown["phone"], "Birthdate": born,
                              "MailingCountry": COUNTRY[office]})
        changes = [(events["ends"][k], WORDS[office][k + 1]) for k in range(STEPS)
                   if events["ends"][k] and WORDS[office][k + 1] != (WORDS[office][k] if k else None)]
        # The Dutch word for license and references is written once, when both are done.
        changes = [c for i, c in enumerate(changes) if i == 0 or c[1] != changes[i - 1][1]]
        if events["later"]:
            changes.append((events["later"], LATER[office]))
        if events["gave_up"]:
            changes = [c for c in changes if c[0] <= events["gave_up"] or c[0] > events["gave_up"]]
            changes.append((events["gave_up"], WITHDRAWN[office]))
        changes += events.get("extra", [])
        changes.sort(key=lambda c: (str(c[0])))
        self.history.append({"ParentId": app, "Field": "created", "OldValue": "", "NewValue": "",
                             "CreatedDate": stamp(events["start"], 8)})
        status = WORDS[office][0]
        for i, (when, word) in enumerate(changes):
            moment = when if isinstance(when, datetime) else None
            self.history.append({"ParentId": app, "Field": "Status__c", "OldValue": status, "NewValue": word,
                                 "CreatedDate": stamp(moment or when, 9 + i)})
            status = word
        self.apps.append({"Id": app, "Contact__c": contact, "Office__c": office,
                          "Profession__c": shown.get("profession", "Nurse"),
                          "License_Register__c": shown["register"], "License_Number__c": shown["license"],
                          "CreatedDate": stamp(events["start"], 8), "Status__c": status,
                          "Last_Heard_From__c": self.heard(outcome, events).isoformat()})
        self.answers.append({"ApplicationId": app, "Person": who, "Counted": int(counted),
                             "Step": step, "Outcome": "waiting" if outcome == "later" else outcome})
        return app, contact


def stamp(when, hour):
    if isinstance(when, datetime):
        return when.strftime("%Y-%m-%dT%H:%M:%S.000+0000")
    return f"{when.isoformat()}T{min(hour, 23):02d}:00:00.000+0000"


def traps(s):
    """The hard cases, written by hand. Each comment names the trap."""
    def who(name):
        return f"trap-{name}"

    # Twins: same birth date, same family email, two people.
    ilse = s.someone("NL")
    mirte = dict(ilse, first="Mirte", license="DEMO-90002", phone="+31 6 00090002")
    s.application("NL", ilse, who("twin-a"), "ready", 5)
    s.application("NL", mirte, who("twin-b"), "gave_up", 3)
    # Changed her last name between two applications.
    name = s.someone("US")
    s.application("US", name, who("rename"), "gave_up", 3, counted=False)
    s.application("UK", name, who("rename"), "ready", 5, last="Harlow-" + name["last"],
                  register="UK", license="DEMO-90010")
    # Two nurses with the same name and the same country.
    one = s.someone("UK")
    two = dict(s.someone("UK"), first=one["first"], last=one["last"])
    s.application("UK", one, who("namesake-a"), "ready", 5)
    s.application("UK", two, who("namesake-b"), "gave_up", 3)
    # Licenses in two American states.
    states = s.someone("US")
    s.application("US", states, who("two-states"), "gave_up", 3, counted=False, register="US-TX")
    s.application("US", states, who("two-states"), "ready", 5, register="US-OH", license="DEMO-90020")
    # Registered in the United Kingdom and the Netherlands: two numbers, one person.
    both = s.someone("UK")
    s.application("UK", both, who("uk-nl"), "gave_up", 4, counted=False)
    s.application("NL", both, who("uk-nl"), "ready", 5, register="NL", license="DEMO-90030")
    # The American list writes the month first.
    order = dict(s.someone("US"), born=date(1991, 3, 9))
    s.application("US", order, who("month-first"), "ready", 5)
    s.application("UK", order, who("month-first"), "gave_up", 3, counted=False,
                  register="UK", license="DEMO-90040")
    # An accent, and "van der" written three ways.
    renee = dict(s.someone("NL"), first="Renée", last="van der Velde")
    s.application("NL", renee, who("van-der"), "ready", 5)
    s.application("UK", renee, who("van-der"), "gave_up", 3, counted=False, first="Renee",
                  last="Vandervelde", register="UK", license="DEMO-90050")
    s.application("US", renee, who("van-der"), "gave_up", 2, counted=False, last="Velde, van der",
                  register="US-WA", license="DEMO-90051")
    # Withdrew in spring, applied again in summer.
    again = s.someone("US")
    spring = {"length": [5, 12, 30, 2, 5], "ends": [date(2026, 2, 7), date(2026, 2, 19), None, None, None],
              "start": date(2026, 2, 2), "gave_up": date(2026, 3, 20), "later": None}
    s.application("US", again, who("again"), "gave_up", 3, counted=False, events=spring)
    s.application("US", again, who("again"), "waiting", 2)
    # A clerk set the status back and forward again on one day.
    clerk = s.someone("US")
    events = s.timeline("US", "ready", 5)
    day = events["ends"][2]
    events["extra"] = [(datetime(day.year, day.month, day.day, 15, 0), "Interview invite sent"),
                       (datetime(day.year, day.month, day.day, 15, 20), "Interview complete")]
    s.application("US", clerk, who("clerk"), "ready", 5, events=events)
    # A step finished after the day of giving up.
    after = s.someone("UK")
    events = {"length": [6, 12, 35, 30, 5],
              "ends": [date(2026, 5, 10), date(2026, 5, 22), date(2026, 6, 26), date(2026, 7, 26), None],
              "start": date(2026, 5, 4), "gave_up": date(2026, 7, 10), "later": None}
    s.application("UK", after, who("after-giving-up"), "gave_up", 4, events=events)
    # A check that ended on sailing day itself.
    last = s.someone("UK")
    events = {"length": [6, 12, 40, 30, 5],
              "ends": [date(2026, 9, 25), date(2026, 10, 7), SAIL, None, None],
              "start": date(2026, 9, 19), "gave_up": None, "later": None}
    s.application("UK", last, who("sailing-day"), "waiting", 4, events=events)
    # Somebody who is no nurse in the nurses' list.
    other = dict(s.someone("US"), profession="Physiotherapist")
    s.application("US", other, "not-a-nurse", "ready", 5)


def doubles(s):
    """Nurses who stand in two offices' lists, with more or less in common."""
    rng = s.rng

    def pair(who, home, away, **change):
        person = s.someone(home)
        s.application(away, person, who, "gave_up", rng.choice([2, 3, 3]), counted=False,
                      register="UK" if away == "UK" else "NL" if away == "NL" else "US-FL",
                      license=f"DEMO-{80000 + s.number()}", **change)
        best = s.application(home, person, who, "ready", 5)
        return person, best

    for i in range(4):
        pair(f"double-mail-{i}", *[("US", "UK"), ("UK", "NL"), ("NL", "UK"), ("US", "NL")][i],
             phone=f"+44 7700 8{i:05d}")
    for i in range(3):
        pair(f"double-phone-{i}", *[("UK", "NL"), ("NL", "UK"), ("UK", "US")][i], email=f"other{i}@example.net")
    # A short form of the first name: a contradiction, so a person has to look.
    for i, confirmed in enumerate([True, False]):
        person = s.someone("UK")
        short = person["first"][:3] + "y"
        away = s.application("US", person, f"double-short-{i}", "gave_up", 3, counted=False,
                             first=short, register="US-FL", license=f"DEMO-{81000 + i}")
        home = s.application("UK", person, f"double-short-{i}", "ready", 5)
        if confirmed:
            s.confirmed.append({"ContactA": away[1], "ContactB": home[1], "By": "Coordinator R. Ashdown",
                                "On": "2026-10-06"})
    # New email and new phone: only name and birth date agree. Too little.
    for i, confirmed in enumerate([True, False, False]):
        person = s.someone("NL")
        away = s.application("UK", person, f"double-moved-{i}", "gave_up", 3, counted=False,
                             register="UK", license=f"DEMO-{82000 + i}",
                             email=f"moved{i}@example.net", phone=f"+44 7700 7{i:05d}")
        home = s.application("NL", person, f"double-moved-{i}", "ready", 5)
        if confirmed:
            s.confirmed.append({"ContactA": away[1], "ContactB": home[1], "By": "Coordinator R. Ashdown",
                                "On": "2026-10-13"})
    # Nothing at all in common but the person: no count can find this one.
    person = s.someone("US")
    s.application("UK", person, "double-hidden", "gave_up", 3, counted=False, last="Fairley", register="UK",
                  license="DEMO-83000", email="fairley@example.net", phone="+44 7700 600000")
    s.application("US", person, "double-hidden", "ready", 5)


def build(seed):
    s = Season(seed)
    traps(s)
    doubles(s)
    for office in ("US", "UK", "NL"):  # a status word the table does not know
        s.application(office, s.someone(office), f"unknown-{office}", "waiting", 2,
                      events={"length": [5, 12, 30, 2, 5], "ends": [None] * STEPS, "start": date(2026, 8, 3),
                              "gave_up": None, "later": None, "extra": [(date(2026, 9, 1), UNKNOWN[office])]})
        s.answers[-1]["Person"] = "unknown-status"
    plan = [(office, outcome, step) for outcome, step, *counts in QUOTA
            for office, n in zip(("US", "UK", "NL"), counts) for _ in range(n)]
    s.rng.shuffle(plan)
    room = TOTAL - len(s.apps)
    plan = plan[:room] + [("US", "waiting", 2)] * max(0, room - len(plan))
    for i, (office, outcome, step) in enumerate(plan):
        s.application(office, s.someone(office), f"p{i:03d}", outcome, step)
    return s


def write(folder, name, rows, fields):
    with open(folder / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(seed, folder):
    s = build(seed)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    order = {a["Id"]: i for i, a in enumerate(sorted(s.apps, key=lambda a: (a["CreatedDate"], a["Id"])))}
    s.apps.sort(key=lambda a: order[a["Id"]])
    write(folder, "answers.csv", s.answers, ["ApplicationId", "Person", "Counted", "Step", "Outcome"])
    write(folder, "contacts.csv", s.contacts,
          ["Id", "FirstName", "LastName", "Email", "Phone", "Birthdate", "MailingCountry"])
    write(folder, "applications.csv", s.apps,
          ["Id", "Contact__c", "Office__c", "Profession__c", "License_Register__c", "License_Number__c",
           "CreatedDate", "Status__c", "Last_Heard_From__c"])
    write(folder, "history.csv", s.history, ["ParentId", "Field", "OldValue", "NewValue", "CreatedDate"])
    write(folder, "confirmed.csv", s.confirmed, ["ContactA", "ContactB", "By", "On"])
    print(f"{len(s.apps)} applications in {folder}")


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2])
