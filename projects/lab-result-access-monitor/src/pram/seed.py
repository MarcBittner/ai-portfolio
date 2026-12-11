"""Two synthetic weeks of record access at a made-up cancer diagnostics lab. Every person and record is invented."""

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Staff:
    id: str
    name: str
    role: str
    surname: str
    zip: str = ""


@dataclass(frozen=True)
class Patient:
    id: str
    name: str
    surname: str
    zip: str
    staff_id: str = ""


@dataclass(frozen=True)
class Link:
    """A recorded reason for this staff member to open this chart, valid for a range of days."""

    id: str
    staff: str
    patient: str
    kind: str
    start: int
    end: int


@dataclass(frozen=True)
class Event:
    id: str
    day: int
    hour: int
    minute: int
    staff: str
    patient: str
    action: str = "view"
    section: str = "lab results"
    reason: str = ""


SERVICE_SCOPES = {"svc-reminders": {"specimen pickups", "contact"}}

STAFF = [
    Staff("n-okafor", "Dana Okafor", "lab technician", "Okafor", "11201"),
    Staff("n-reyes", "Luis Reyes", "lab technician", "Reyes", "94110"),
    Staff("m-chen", "Amy Chen", "bioinformatics scientist", "Chen", "60614"),
    Staff("p-shah", "Ravi Shah", "pathologist", "Shah", "78704"),
    Staff("c-brooks", "Tia Brooks", "client services", "Brooks", "30307"),
    Staff("b-novak", "Evan Novak", "billing", "Novak", "02139"),
    Staff("l-haddad", "Mona Haddad", "genetic counselor", "Haddad", "80205"),
    Staff("t-ito", "Ken Ito", "lab technician", "Ito", "98103"),
    Staff("svc-reminders", "Specimen pickup scheduler", "service account", ""),
]

_SURNAMES = ["Abbott", "Bishop", "Castro", "Delgado", "Ellis", "Fuentes", "Garner", "Hughes", "Ibarra", "Jensen",
             "Kaur", "Lowe", "Mendez", "Nash", "Ortiz", "Pratt", "Quinn", "Rosen", "Sato", "Tran"]
_FIRST = ["Ada", "Bea", "Cleo", "Dina", "Eve", "Faye", "Gia", "Hana", "Iris", "June", "Kit", "Lena", "Mira", "Noor",
          "Opal", "Pia", "Rhea", "Suki", "Tess", "Uma"]

FAMILY = "pt-901"
COWORKER = "pt-902"
TRANSFERRED = "pt-903"
ONCALL = "pt-904"
BREAKGLASS = "pt-905"
COVER = "pt-906"


def build() -> tuple[dict, dict, list[Link], list[Event]]:
    rng = random.Random(7)
    staff = {s.id: s for s in STAFF}
    patients = {}
    for i in range(80):
        pid = f"pt-{100 + i}"
        sur = _SURNAMES[i % 20]
        patients[pid] = Patient(pid, f"{_FIRST[(i * 7) % 20]} {sur}", sur, f"{10000 + i * 37}")
    for p in (Patient(FAMILY, "Nia Okafor", "Okafor", "11201"),
              Patient(COWORKER, "Amy Chen", "Chen", "60614", staff_id="m-chen"),
              Patient(TRANSFERRED, "Joy Mercer", "Mercer", "85004"),
              Patient(ONCALL, "Sam Whitlock", "Whitlock", "43004"),
              Patient(BREAKGLASS, "Ren Calloway", "Calloway", "19104"),
              Patient(COVER, "Lia Sorensen", "Sorensen", "55401")):
        patients[p.id] = p

    links: list[Link] = []
    events: list[Event] = []

    def link(sid, pid, kind, start=1, end=14):
        links.append(Link(f"R{len(links) + 1:03d}", sid, pid, kind, start, end))

    def ev(day, hour, minute, sid, pid, **kw):
        events.append(Event(f"E{len(events) + 1:04d}", day, hour, minute, sid, pid, **kw))

    clinicians = ["n-okafor", "n-reyes", "m-chen", "p-shah", "c-brooks", "l-haddad", "t-ito"]
    panel = {sid: [f"pt-{100 + i}" for i in range(80) if i % len(clinicians) == k] for k, sid in enumerate(clinicians)}
    for sid, pids in panel.items():
        for pid in pids:
            link(sid, pid, "assigned case")
    billing = [f"pt-{100 + i}" for i in range(0, 80, 4)]
    for pid in billing:
        link("b-novak", pid, "open claim")
    reminders = [f"pt-{100 + i}" for i in range(80)]
    for pid in reminders:
        link("svc-reminders", pid, "scheduled specimen pickup")

    for day in range(1, 15):
        for sid in clinicians:
            for pid in rng.sample(panel[sid], 4):
                ev(day, rng.randint(8, 17), rng.randint(0, 59), sid, pid)
        for pid in rng.sample(billing, 3):
            ev(day, rng.randint(9, 16), rng.randint(0, 59), "b-novak", pid, section="claims")
        for pid in rng.sample(reminders, 3):
            ev(day, 6, rng.randint(0, 59), "svc-reminders", pid, section="specimen pickups")
        # legitimate night work: sequencers run overnight and a technician checks results at 2am
        night = rng.choice(["n-reyes", "m-chen", "n-okafor"])
        ev(day, rng.choice([1, 2, 3, 23]), rng.randint(0, 59), night, rng.choice(panel[night]))

    # Legitimate look-alikes
    link("n-reyes", ONCALL, "on-call: overnight sequencing run failed QC on this sample", 6, 6)
    ev(6, 2, 14, "n-reyes", ONCALL)
    ev(6, 2, 31, "n-reyes", ONCALL, section="sample QC metrics")
    ev(9, 3, 5, "p-shah", BREAKGLASS, reason="break-glass: treating oncologist on the phone, therapy decision today, case not assigned to me")
    link("l-haddad", COVER, "shift cover for a colleague", 10, 12)
    ev(11, 11, 20, "l-haddad", COVER)

    # What should be caught
    for d, h, m in ((4, 21, 47), (8, 22, 3), (12, 21, 15)):
        ev(d, h, m, "n-okafor", FAMILY, section="germline test results")
    ev(7, 13, 2, "t-ito", COWORKER, section="tumor sequencing report")
    link("c-brooks", TRANSFERRED, "assigned case", 1, 5)
    ev(3, 10, 0, "c-brooks", TRANSFERRED)
    for d in (9, 13):
        ev(d, 19, 40, "c-brooks", TRANSFERRED, section="lab results")
    for k in range(46):
        ev(10, 4, k, "b-novak", f"pt-{101 + k}", action="export", section="demographics")
    for k, pid in enumerate(reminders[:6]):
        ev(5, 6, 10 + k, "svc-reminders", pid, section="lab results")

    events.sort(key=lambda e: (e.day, e.hour, e.minute, e.id))
    return staff, patients, links, events
