"""Makes the made-up season: the right answer for every application first, then the files from it.

    python tools/make_data.py SEED OUTPUT_FOLDER

Each person gets a journey (which days each step ended, or where it stopped). truth.csv is written from that
journey alone. The three files per office are then rendered from the same journey, with each office's own
status words, date order and spelling. The counting code imports nothing from here.
"""

import csv
import random
import sys
from datetime import date, timedelta
from pathlib import Path

SAILING = date(2026, 11, 16)
EXPORT = date(2027, 1, 4)
OPENED = date(2026, 1, 5)
APPLICATIONS = 240
OFFICES = ("us", "uk", "nl")

# One word list per office for the state an application is in after a line of history.
WORDS = {
    "us": {"started": "New", "form": "Application Submitted", "scheduled": "Interview Scheduled",
           "interview": "Interview Completed", "license": "License Verified", "sent_back": "Reference Returned - Wrong Form",
           "refs": "References Received", "ready": "Cleared to Sail", "withdrawn": "Withdrawn"},
    "uk": {"started": "Enquiry started", "form": "Form received", "scheduled": "Interview booked",
           "interview": "Interview done", "license": "PIN checked", "sent_back": "Reference not on our form",
           "refs": "References complete", "ready": "Ready to deploy", "withdrawn": "Candidate withdrew"},
    # The Dutch "Compleet" says two things at once: references are in and the dates are agreed.
    "nl": {"started": "Aangemeld", "form": "Formulier binnen", "scheduled": "Gesprek gepland",
           "interview": "Gesprek gehad", "license": "BIG gecontroleerd", "sent_back": "Referentie op ander formulier",
           "chasing": "Wacht op referenties en data", "ready": "Compleet", "withdrawn": "Teruggetrokken"},
}

FIRST = ["Amelia", "Bianca", "Carmen", "Daniel", "Elise", "Fatima", "Grace", "Hannah", "Imani", "Joris", "Katya",
         "Liam", "Maya", "Noor", "Olivia", "Priya", "Quinn", "Rosa", "Sanne", "Tess", "Uma", "Vera", "Wim", "Yara",
         "Zoe", "Femke", "Ingrid", "Marlon", "Nadia", "Owen", "Paula", "Ruben", "Selma", "Thijs", "Lotte", "Aisha"]
LAST = ["Abbott", "Bakker", "Castillo", "Dawson", "Ellis", "Fischer", "Garcia", "Hughes", "Ibrahim", "Jansen",
        "Kowalski", "Lindqvist", "Mensah", "Novak", "Okafor", "Petrov", "Quist", "Ramirez", "Smit", "Turner",
        "Usman", "Vos", "Walker", "Xu", "Young", "Zhou", "de Boer", "Marsh", "Patel", "Reyes", "Holm", "Brandt",
        "Carver", "Dekker", "Foster", "Greene", "Hale", "Iqbal", "Kerr", "Lowe"]

STATES = ["TX", "CO", "OH", "WA", "GA", "NY"]


def day(d: date) -> str:
    return d.isoformat()


class Maker:
    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        self.contacts: list[dict] = []
        self.apps: list[dict] = []
        self.history: list[dict] = []
        self.truth: list[dict] = []
        self.confirmed: list[dict] = []
        self.count = 0
        self.people = 0
        names = [(f, x) for f in FIRST for x in LAST]
        self.rng.shuffle(names)
        self.names = names

    def between(self, low: int, high: int) -> int:
        return self.rng.randint(low, high)

    # --- a person -----------------------------------------------------------------------------------------

    def person(self, office: str, **fixed) -> dict:
        self.people += 1
        n = self.people
        first, last = self.names.pop()
        born = date(1968, 1, 1) + timedelta(days=self.between(0, 12000))
        who = {"key": f"P{n:03d}", "first": first, "last": last, "born": born,
               "email": f"{first}.{last}{n}@example.org".replace(" ", "").lower(),
               "phone": {"us": f"+1555{100000 + n * 7}", "uk": f"+447700{900000 + n * 7}",
                         "nl": f"+3160000{n:04d}"}[office],
               "country": {"us": "United States", "uk": "United Kingdom", "nl": "Netherlands"}[office],
               "number": f"{n * 37 % 100000:05d}", "state": self.rng.choice(STATES)}
        who.update(fixed)
        return who

    # --- one application ----------------------------------------------------------------------------------

    def durations(self, office: str) -> dict:
        return {"form": self.between(0, 3), "interview": self.between(9, 22), "license": self.between(20, 38),
                "references": self.between(12, 26), "dates": 0 if office == "nl" else self.between(3, 9)}

    def journey(self, office: str, fate: str, step: str = "", created: date | None = None,
                interview: int | None = None) -> dict:
        """The days each step ended, and where and how the journey stopped."""
        d = self.durations(office)
        if interview is not None:
            d["interview"] = interview
        plan = {"fate": fate, "step": step, "sent_back": None, "gave_up": None, "heard": None, "ends": {}}
        order = ["form", "interview", "license", "references", "dates"]
        start = None
        if fate in ("ready", "late", "late_form", "late_dates"):
            extra = 0
            if fate == "late_form" or (fate == "ready" and office == "nl" and self.rng.random() < 0.15):
                extra = self.between(30, 38) if fate == "late_form" else self.between(8, 14)
            total = sum(d.values()) + extra
            overlap = min(d["interview"], d["license"])
            if fate == "ready":
                start = OPENED + timedelta(days=self.between(0, (SAILING - OPENED).days - total - 1))
            elif fate == "late":
                # Later than any wait for dates, so only an earlier check would have helped.
                start = SAILING + timedelta(days=self.between(10, max(10, overlap - 1))) - timedelta(days=total)
            elif fate == "late_form":
                start = SAILING + timedelta(days=self.between(overlap + 1, extra - 1)) - timedelta(days=total)
            else:
                start = SAILING + timedelta(days=self.between(1, max(1, d["dates"] - 1))) - timedelta(days=total)
            when = start
            for name in order:
                when += timedelta(days=d[name])
                if name == "references" and extra:
                    plan["sent_back"] = when
                    when += timedelta(days=extra)
                plan["ends"][name] = when
            plan["heard"] = min(SAILING, plan["ends"]["dates"])
        else:
            done = order[: order.index(step)]
            before = sum(d[name] for name in done)
            if fate == "gave_up":
                low, high = {"license": (10, 39), "references": (2, 13), "dates": (1, 2)}.get(step, (3, 24))
                waited = self.between(low, high)
                gave_up = OPENED + timedelta(days=self.between(before + waited, (SAILING - OPENED).days - 1))
                start = gave_up - timedelta(days=before + waited)
                plan["gave_up"] = gave_up
                plan["heard"] = gave_up
            elif fate == "silent":
                last = date(2026, 9, 10)
                start = OPENED + timedelta(days=self.between(0, max(0, (last - OPENED).days - before - 5)))
                plan["heard"] = start + timedelta(days=before + self.between(0, 5))
            else:  # waiting
                running = self.between(1, max(2, d[step] - 2))
                start = SAILING - timedelta(days=before + running)
                if step == "form":
                    start = SAILING - timedelta(days=self.between(1, 20))
                if step == "interview":
                    start = SAILING - timedelta(days=d["form"] + self.between(1, 45))
                plan["heard"] = SAILING - timedelta(days=self.between(0, 12))
            when = start
            for name in done:
                when += timedelta(days=d[name])
                plan["ends"][name] = when
        if created is not None:
            shift = created - start
            start = created
            plan["ends"] = {k: v + shift for k, v in plan["ends"].items()}
            plan.update({k: plan[k] + shift for k in ("gave_up", "heard", "sent_back") if plan[k]})
        plan["created"] = start
        return plan

    # --- rendering ----------------------------------------------------------------------------------------

    def lines(self, office: str, plan: dict) -> list[tuple[date, str]]:
        words = WORDS[office]
        out = [(plan["created"], words["started"])]
        ends = plan["ends"]
        if "form" in ends:
            out.append((ends["form"], words["form"]))
            wait = ends.get("interview")
            booked = ends["form"] + timedelta(days=3)
            if booked < (wait or plan["gave_up"] or SAILING):
                out.append((booked, words["scheduled"]))
        if "interview" in ends:
            out.append((ends["interview"], words["interview"]))
        if "license" in ends:
            out.append((ends["license"], words["license"]))
            if office == "nl":
                out.append((ends["license"] + timedelta(days=1), words["chasing"]))
        if plan["sent_back"]:
            out.append((plan["sent_back"], words["sent_back"]))
        if "references" in ends and office != "nl":
            out.append((ends["references"], words["refs"]))
        if "dates" in ends:
            out.append((ends["dates"], words["ready"]))
        if plan["gave_up"]:
            out.append((plan["gave_up"], words["withdrawn"]))
        return out

    def add(self, office: str, who: dict, plan: dict, *, role: str = "Nurse", answer: tuple | None = None,
            counted: str = "yes", register: str | None = None, number: str | None = None,
            lines: list | None = None, spelled: tuple | None = None, born: date | None = None,
            email: str | None = None, phone: str | None = None) -> str:
        self.count += 1
        app = f"APP-{office.upper()}-{self.count:04d}"
        contact = f"C-{office.upper()}-{self.count:04d}"
        born = born or who["born"]
        written = {"us": born.strftime("%m/%d/%Y"), "uk": born.strftime("%d/%m/%Y"),
                   "nl": born.strftime("%d-%m-%Y")}[office]
        first, last = spelled or (who["first"], who["last"])
        self.contacts.append({"office": office, "Id": contact, "FirstName": first, "LastName": last,
                              "Email": who["email"] if email is None else email,
                              "Phone": who["phone"] if phone is None else phone,
                              "Birthdate": written, "MailingCountry": who["country"]})
        register = register or {"us": f"US-{who['state']}", "uk": "GB", "nl": "NL"}[office]
        number = number or f"SAMPLE-{register}-{who['number']}"
        lines = lines if lines is not None else self.lines(office, plan)
        lines = sorted((x for x in lines if x[0] <= EXPORT), key=lambda x: x[0])
        old = ""
        for n, (when, word) in enumerate(lines):
            self.history.append({"office": office, "ParentId": app, "Field": "Status__c", "OldValue": old,
                                 "NewValue": word, "CreatedDate": f"{day(when)}T{8 + n % 12:02d}:15:00Z"})
            old = word
        heard = plan["heard"]
        self.apps.append({"office": office, "Id": app, "Contact__c": contact, "Role__c": role,
                          "License_Register__c": register, "License_Number__c": number,
                          "CreatedDate": f"{day(plan['created'])}T08:00:00Z", "Status__c": old,
                          "Last_Heard_From__c": day(heard) if heard else ""})
        step, outcome = answer or self.answer(plan)
        self.truth.append({"ApplicationId": app, "Person": who["key"], "Step": step, "Outcome": outcome,
                           "Counted": counted})
        return app

    @staticmethod
    def answer(plan: dict) -> tuple[str, str]:
        """The right step and outcome on sailing day, read from the journey."""
        if plan["ends"].get("dates") and plan["ends"]["dates"] <= SAILING and not plan["gave_up"]:
            return "dates", "ready"
        step = next(s for s in ["form", "interview", "license", "references", "dates"]
                    if s not in plan["ends"] or plan["ends"][s] > SAILING)
        if plan["gave_up"]:
            return plan["step"], "gave_up"
        if plan["fate"] == "silent":
            return step, "silent"
        return step, "waiting"


def office_for(rng: random.Random) -> str:
    return rng.choices(OFFICES, weights=(45, 33, 22))[0]


def random_people(m: Maker) -> None:
    quotas = [
        ("gave_up", "form", 6), ("gave_up", "interview", 11), ("gave_up", "license", 30),
        ("gave_up", "references", 12), ("gave_up", "dates", 1),
        ("silent", "form", 4), ("silent", "interview", 6), ("silent", "license", 5),
        ("silent", "references", 3),
        ("waiting", "form", 2), ("waiting", "interview", 30), ("waiting", "license", 4),
        ("waiting", "references", 4), ("waiting", "dates", 1),
    ]
    for fate, step, n in quotas:
        # The seed moves each kind by up to a fifth, so a second set is not the first with other names.
        for _ in range(n + m.between(-(n // 5), n // 5)):
            office = office_for(m.rng)
            if step == "dates" and office == "nl":
                office = "uk"
            m.add(office, m.person(office), m.journey(office, fate, step))
    for office, n in (("us", 5), ("uk", 4), ("nl", 2)):
        for _ in range(n + m.between(-1, 1)):
            m.add(office, m.person(office), m.journey(office, "late"))
    for office, n in (("nl", 5), ("uk", 1)):
        for _ in range(n):
            m.add(office, m.person(office), m.journey(office, "late_form"))
    m.add("us", m.person("us"), m.journey("us", "late_dates"))

    # Applied in two countries, sails with one: the other file is left open at the dates and then closed.
    for n in range(23 + m.between(-3, 3)):
        home, other = m.rng.choice([("us", "uk"), ("uk", "us"), ("nl", "uk"), ("nl", "us")])
        who = m.person(home)
        sails = m.journey(home, "ready")
        m.add(home, who, sails)
        # The second office takes over the interview already held, so it stands on the day the form came in.
        second = m.journey(other, "gave_up", "dates", interview=0)
        # Closed after the nurse was cleared elsewhere, never later than the day before sailing.
        closed = min(SAILING - timedelta(days=1), sails["ends"]["dates"] + timedelta(days=m.between(2, 20)))
        shift = closed - second["gave_up"]
        if second["created"] + shift < OPENED:
            shift = OPENED - second["created"]
        second = {**second, "created": second["created"] + shift, "gave_up": second["gave_up"] + shift,
                  "heard": second["gave_up"] + shift, "ends": {k: v + shift for k, v in second["ends"].items()}}
        reg = {"us": f"US-{who['state']}", "uk": "GB", "nl": "NL"}[other]
        m.add(other, who, second, register=reg, number=f"SAMPLE-{reg}-{who['number']}", answer=("dates", "ready"))

    # Faults no rule can see: the nurse said on the telephone that they stop, and no status was changed.
    for fate, step in (("waiting", "license"), ("waiting", "interview"), ("silent", "references")):
        office = office_for(m.rng)
        m.add(office, m.person(office), m.journey(office, fate, step), answer=(step, "gave_up"))

    # Nothing in common between the two files but the name: no rule may join these.
    for _ in range(2):
        who = m.person("us")
        m.add("us", who, m.journey("us", "ready"), answer=("dates", "ready"))
        elsewhere = {**who, "born": who["born"] + timedelta(days=400), "email": f"work.{who['email']}",
                     "phone": who["phone"] + "9", "country": "United Kingdom", "number": "9" + who["number"][1:]}
        m.add("uk", elsewhere, m.journey("uk", "gave_up", "interview"), answer=("dates", "ready"))


def traps(m: Maker) -> None:
    """Written by hand. Each is a case a simple program gets wrong."""
    # Twins: one birth date, one family email, two people.
    born = date(1996, 5, 11)
    for first, fate, step in (("Ada", "ready", ""), ("Ida", "gave_up", "license")):
        twin = m.person("us", first=first, last="Lindahl", born=born, email="family.lindahl@example.org")
        m.add("us", twin, m.journey("us", fate, step))
    # A new last name between two applications; same birth date and telephone.
    who = m.person("uk", first="Helen", last="Murray", born=date(1988, 2, 19))
    m.add("uk", who, m.journey("uk", "gave_up", "references", created=date(2026, 1, 20)))
    m.add("uk", who, m.journey("uk", "ready", created=date(2026, 6, 2)), spelled=("Helen", "Okoro"),
          email="helen.okoro@example.org")
    m.truth[-2].update(Step="dates", Outcome="ready")
    # Two nurses with one name in one country.
    for born, fate, step in ((date(1979, 8, 2), "ready", ""), (date(1993, 12, 14), "gave_up", "license")):
        m.add("nl", m.person("nl", first="Anna", last="de Vries", born=born), m.journey("nl", fate, step))
    # Licenses in two American states.
    who = m.person("us", first="Dolores", last="Banks", born=date(1981, 3, 27), number="31001")
    m.add("us", who, m.journey("us", "ready"), register="US-TX", number="SAMPLE-US-TX-31001")
    m.add("us", who, m.journey("us", "gave_up", "interview"), register="US-CO", number="SAMPLE-US-CO-31002",
          answer=("dates", "ready"))
    # Registered in the United Kingdom and in the Netherlands: two numbers, one person.
    who = m.person("uk", first="Marit", last="Hoek", born=date(1990, 10, 9), number="31010")
    m.add("uk", who, m.journey("uk", "gave_up", "license"), answer=("dates", "ready"))
    m.add("nl", who, m.journey("nl", "ready"), number="SAMPLE-NL-31011", email="m.hoek.nl@example.org")
    # Day before month in one list, month before day in the other: 07/03 and 03/07 are one birth date.
    who = m.person("us", first="Keisha", last="Obi", born=date(1991, 3, 7), number="31020")
    m.add("us", who, m.journey("us", "gave_up", "references"), answer=("dates", "ready"))
    m.add("uk", who, m.journey("uk", "ready"), number="SAMPLE-GB-31021")
    # An accent and a Dutch "van der", written three ways.
    who = m.person("nl", first="Renée", last="van der Berg", born=date(1985, 6, 30), number="31030")
    m.add("nl", who, m.journey("nl", "ready"))
    m.add("uk", who, m.journey("uk", "gave_up", "interview"), spelled=("Renee", "Vanderberg"),
          number="SAMPLE-GB-31031", answer=("dates", "ready"))
    m.add("us", who, m.journey("us", "gave_up", "license"), spelled=("Renee", "Berg, van der"),
          number="SAMPLE-US-NY-31032", register="US-NY", email="renee.vdberg@example.org", answer=("dates", "ready"))
    # Stopped in spring, applied again in summer: two tries, one person, the last try counts.
    who = m.person("us", first="Tamsin", last="Reed", born=date(1994, 1, 23))
    m.add("us", who, m.journey("us", "gave_up", "license", created=date(2026, 2, 9)), answer=("license", "waiting"))
    plan = m.journey("us", "waiting", "license")
    m.add("us", who, plan)
    # A clerk set a status back and forward again on one day.
    who = m.person("uk", first="Gita", last="Rao")
    plan = m.journey("uk", "waiting", "references")
    lines = m.lines("uk", plan)
    words = WORDS["uk"]
    slip = plan["ends"]["license"]
    lines += [(slip, words["interview"]), (slip, words["license"])]
    m.add("uk", who, plan, lines=lines)
    # The check came back after the day the nurse gave up.
    who = m.person("us", first="Noelle", last="Price")
    plan = m.journey("us", "gave_up", "license", created=date(2026, 5, 4))
    late = plan["gave_up"] + timedelta(days=6)
    m.add("us", who, plan, lines=m.lines("us", plan) + [(late, WORDS["us"]["license"])])
    # The check ended on sailing day itself.
    who = m.person("nl", first="Saskia", last="Kuipers")
    plan = m.journey("nl", "waiting", "references")
    shift = SAILING - plan["ends"]["license"]
    plan = {**plan, "created": plan["created"] + shift, "ends": {k: v + shift for k, v in plan["ends"].items()},
            "heard": SAILING}
    lines = [x for x in m.lines("nl", plan) if x[0] <= SAILING]
    m.add("nl", who, plan, lines=lines)
    # Not a nurse, in the nurses' list.
    who = m.person("uk", first="Peter", last="Lang")
    m.add("uk", who, m.journey("uk", "waiting", "license"), role="Electrician", counted="not a nurse")
    # Status words the table does not know.
    for office, word in (("us", "On Hold - see notes"), ("uk", "Parked"), ("nl", "Zie opmerking")):
        who = m.person(office)
        plan = m.journey(office, "waiting", "license")
        m.add(office, who, plan, lines=m.lines(office, plan) + [(SAILING - timedelta(days=1), word)],
              counted="status not known")
    # The rules cannot decide these; a coordinator confirmed them.
    for a_office, b_office, first, last, born in (
            ("us", "uk", "Joy", "Adeyemi", date(1987, 11, 5)), ("uk", "nl", "Elin", "Sand", date(1992, 4, 16)),
            ("nl", "us", "Bram", "Peeters", date(1983, 9, 21))):
        who = m.person(a_office, first=first, last=last, born=born)
        a = m.add(a_office, who, m.journey(a_office, "ready"))
        b = m.add(b_office, who, m.journey(b_office, "gave_up", "interview"), answer=("dates", "ready"),
                  email=f"{first.lower()}@mail.example.org", phone="", number=None,
                  register={"us": "US-WA", "uk": "GB", "nl": "NL"}[b_office])
        m.confirmed.append({"ApplicationA": a, "ApplicationB": b, "By": "R. Holloway, coordinator (made up)",
                            "Date": "2026-12-14"})


def build(seed: int) -> Maker:
    m = Maker(seed)
    traps(m)
    random_people(m)
    while m.count < APPLICATIONS:
        office = office_for(m.rng)
        m.add(office, m.person(office), m.journey(office, "ready"))
    assert m.count == APPLICATIONS, m.count
    return m


def write(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[k for k in rows[0] if k != "office"], extrasaction="ignore",
                           lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(seed: int, out: Path) -> None:
    m = build(seed)
    out.mkdir(parents=True, exist_ok=True)
    m.rng.shuffle(m.truth)
    write(out / "truth.csv", sorted(m.truth, key=lambda r: r["ApplicationId"]))
    for office in OFFICES:
        apps = [r for r in m.apps if r["office"] == office]
        m.rng.shuffle(apps)
        ids = {r["Id"] for r in apps}
        write(out / f"{office}_Contact.csv", [r for r in m.contacts if r["office"] == office])
        write(out / f"{office}_Application__c.csv", apps)
        write(out / f"{office}_Application__History.csv", [r for r in m.history if r["ParentId"] in ids])
    write(out / "confirmed.csv", m.confirmed)


if __name__ == "__main__":
    main(int(sys.argv[1]), Path(sys.argv[2]))
