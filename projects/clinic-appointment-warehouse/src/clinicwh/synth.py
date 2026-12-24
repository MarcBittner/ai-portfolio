"""Invented appointment exports from four clinic systems, each in its own shape."""
import csv
import io
import json
import math
import random
from datetime import date, datetime, timedelta
from functools import cache

TODAY = date(2026, 6, 1)
FIRST = ["Ana", "Ben", "Cara", "Dev", "Elena", "Femi", "Gus", "Hana", "Ivo", "June", "Kofi", "Lena", "Mo", "Nia"]
LAST = ["Abara", "Brandt", "Costa", "Dunn", "Ekberg", "Flores", "Ghosh", "Huang", "Ivanov", "Jarrah", "Kaur", "Lund"]
PROVIDERS = {"north": ["Dr. Amari", "Dr. Bell"], "lakeside": ["Dr. Chen", "Dr. Diaz"],
             "valley": ["Dr. Ebersole", "Dr. Farah"], "harbor": ["Dr. Grant", "Dr. Hale"]}
SIZES = {"north": 1600, "lakeside": 1300, "valley": 1100, "harbor": 900}


def _visits(source: str) -> list[dict]:
    rng = random.Random(f"clinic-{source}")
    patients = []
    for n in range(SIZES[source] // 4):
        born = date(1940, 1, 1) + timedelta(days=rng.randrange(365 * 70))
        patients.append({"id": f"{source[0].upper()}{10000 + n}", "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
                         "born": born, "flaky": rng.betavariate(1.2, 6)})
    out = []
    for n in range(SIZES[source]):
        p = rng.choice(patients)
        day = TODAY - timedelta(days=rng.randrange(-13, 240))
        if day.weekday() > 4:
            day -= timedelta(days=2)
        start = datetime(day.year, day.month, day.day, rng.choice([8, 9, 10, 11, 13, 14, 15, 16]), rng.choice([0, 30]))
        lead = min(int(rng.expovariate(1 / 18)) + 1, 120)
        arm = "two_way" if (int(p["id"][1:]) % 2) else "one_way"
        logit = -3.0 + 0.028 * lead + 4.2 * p["flaky"] + (0.55 if (TODAY - p["born"]).days < 365 * 35 else 0)
        logit += -0.5 if arm == "two_way" else 0
        if start.date() >= TODAY:
            status = "booked"
        elif rng.random() < 0.07:
            status = "cancelled"
        else:
            status = "no_show" if rng.random() < 1 / (1 + math.exp(-logit)) else "attended"
        out.append({"n": n, "patient": p, "start": start, "booked": start - timedelta(days=lead, hours=2),
                    "status": status, "arm": arm, "provider": rng.choice(PROVIDERS[source])})
    return out


def _csv(header: list[str], rows: list[list], delimiter: str = ",") -> str:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=delimiter, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


NORTH_HEADER = ["PatientMRN", "PatientName", "DOB", "ApptDateTime", "BookedOn", "Status", "ReminderType", "Provider"]
NORTH_STATUS = {"attended": "ARR", "no_show": "NS", "cancelled": "CXL", "booked": "SCH"}


def _north_row(v: dict) -> list:
    p = v["patient"]
    return [p["id"], p["name"], p["born"].strftime("%m/%d/%Y"), v["start"].strftime("%m/%d/%Y %H:%M"),
            v["booked"].strftime("%m/%d/%Y %H:%M"), NORTH_STATUS[v["status"]],
            "2W" if v["arm"] == "two_way" else "1W", v["provider"]]


@cache
def north() -> str:
    rows = [_north_row(v) for v in _visits("north")]
    for i in range(7, len(rows), 97):
        rows[i] = [*rows[i][:4], "", *rows[i][5:]]
    for i in range(31, len(rows), 211):
        rows[i] = ["", *rows[i][1:]]
    rows += rows[100:112]
    return _csv(NORTH_HEADER, rows)


@cache
def north_late() -> str:
    """A later file from the same system: corrected outcomes and rows sent a second time."""
    past = [v for v in _visits("north") if v["status"] == "attended" and v["n"] % 97 != 7 and v["n"] % 211 != 31]
    corrected = [_north_row({**v, "status": "no_show"}) for v in past[-18:]]
    resent = [_north_row(v) for v in past[:25]]
    return _csv(NORTH_HEADER, corrected + resent)


@cache
def lakeside() -> str:
    words = {"attended": "Completed", "no_show": "No Show", "cancelled": "Cancelled", "booked": "Scheduled"}
    rows = []
    for v in _visits("lakeside"):
        p, born = v["patient"], v["patient"]["born"].isoformat()
        if v["n"] % 173 == 5:
            born = "2062-01-01"
        status = "see note" if v["n"] % 241 == 11 else words[v["status"]]
        rows.append([p["id"], p["name"], born, v["start"].isoformat(sep=" "), v["booked"].isoformat(sep=" "),
                     status, "B" if v["arm"] == "two_way" else "A", v["provider"]])
    header = ["pt_id", "full_name", "birth_date", "visit_start", "created_at", "outcome", "sms_variant", "clinician"]
    return _csv(header, rows, "|")


@cache
def valley() -> str:
    """JSON lines shaped like a scheduling API, with FHIR Appointment status codes."""
    words = {"attended": "fulfilled", "no_show": "noshow", "cancelled": "cancelled", "booked": "booked"}
    lines = []
    for v in _visits("valley"):
        p = v["patient"]
        start = "not recorded" if v["n"] % 199 == 3 else v["start"].isoformat()
        lines.append(json.dumps({
            "patient_id": p["id"], "patient_name": p["name"], "birthDate": p["born"].isoformat(), "start": start,
            "created": v["booked"].isoformat(), "status": words[v["status"]],
            "reminder": "interactive" if v["arm"] == "two_way" else "notice", "practitioner": v["provider"]}))
    return "\n".join(lines) + "\n"


@cache
def harbor() -> str:
    """The newly acquired clinic: column names nobody has mapped yet."""
    words = {"attended": "KEPT", "no_show": "MISSED", "cancelled": "CANX", "booked": "PENDING"}
    rows = []
    for v in _visits("harbor"):
        p = v["patient"]
        rows.append([v["provider"], words[v["status"]], p["id"], v["booked"].strftime("%d-%b-%Y %H:%M"), p["name"],
                     v["start"].strftime("%d-%b-%Y %H:%M"), p["born"].strftime("%d-%b-%Y"),
                     "REPLY" if v["arm"] == "two_way" else "PLAIN"])
    return _csv(["Seen By", "Disp", "Chart #", "Entered", "Pt", "Slot", "Born", "Txt Msg"], rows)
