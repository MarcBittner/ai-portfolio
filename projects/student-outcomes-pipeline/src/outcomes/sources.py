"""Invented source extracts, plus the incidents a visitor can inject."""

import datetime as dt
import random

import pandas as pd

NOW = dt.datetime(2026, 3, 16, 6, 0)

UNIVERSITIES = ["North Valley State", "Lakeside University", "Harbor Tech", "Pine Ridge College", "Mesa Institute"]
COURSES = ["Intro to Programming", "Data Structures", "Interview Prep", "Applied AI"]
TERMS = ["Fall 2025", "Spring 2026"]
FIRST = ["Ana", "Ben", "Carla", "Dev", "Elena", "Farid", "Grace", "Hugo", "Iman", "Jon", "Kira", "Luis", "Mina",
    "Noor", "Omar", "Priya", "Quinn", "Rosa", "Sam", "Tara"]
LAST = ["Adams", "Brooks", "Chen", "Diaz", "Evans", "Flores", "Gupta", "Hall", "Ito", "Jones", "Khan", "Lopez",
    "Mendez", "Nguyen", "Okafor", "Patel", "Reed", "Silva"]

INCIDENTS = {
    "attendance": "Attendance bot stopped sending",
    "schema": "Clearinghouse file renamed a column",
    "duplicates": "Application database sent rows twice",
    "none": "No incident",
}

# name -> (how it arrives, maximum age in hours)
SOURCES = {
    "enrollments": ("Managed connector from Postgres", 24),
    "attendance": ("Custom connector, attendance bot", 24),
    "clearinghouse": ("File drop, college enrollment", 24 * 35),
    "employment": ("API pull, employment outcomes", 24 * 8),
}


def generate(seed: int = 7) -> dict[str, pd.DataFrame]:
    r = random.Random(seed)
    enrollments, attendance, clearinghouse, employment = [], [], [], []
    for i in range(1, 1201):
        first, last = r.choice(FIRST), r.choice(LAST)
        born = dt.date(2001, 1, 1) + dt.timedelta(days=r.randrange(1800))
        email = f"{first}.{last}{i}@example.edu".lower()
        course = r.choices(COURSES, weights=[4, 3, 2, 1])[0]
        term = r.choice(TERMS)
        habit = r.betavariate(5, 1.6)
        status = "completed" if r.random() < habit * 0.85 else r.choice(["withdrawn", "enrolled"])
        sid = f"S{i:05d}"
        uni = r.choices(UNIVERSITIES, weights=[5, 4, 3, 2, 1])[0]
        enrollments.append((f"E{i:05d}", sid, first, last, email, born, uni, course, term, status, r.random() < 0.04))
        for week in range(8):
            day = NOW.date() - dt.timedelta(days=3 + 7 * week)
            attendance.append((sid, day, r.random() < habit))
        if r.random() < 0.7:
            clearinghouse.append((f"C{i:05d}", first.upper(), last.upper(), born, uni, r.random() < 0.82))
        if status == "completed" and r.random() < 0.35:
            employment.append((email.upper(), r.choice(["software", "data", "it support"]), NOW.date()))
    # Two students who cannot be told apart by name and birth date.
    for n, row in enumerate(enrollments[:3]):
        twin = list(enrollments[600 + n])
        twin[2], twin[3], twin[5] = row[2], row[3], row[5]
        enrollments[600 + n] = tuple(twin)
        clearinghouse.append((f"CT{n}", row[2], row[3], row[5], row[6], True))
    return {
        "enrollments": pd.DataFrame(enrollments, columns=[
            "enrollment_id", "student_id", "first_name", "last_name", "email", "birth_date",
            "university", "course", "term", "status", "directory_opt_out"]),
        "attendance": pd.DataFrame(attendance, columns=["student_id", "session_date", "present"]),
        "clearinghouse": pd.DataFrame(clearinghouse, columns=[
            "record_id", "first_name", "last_name", "birth_date", "college", "enrolled"]),
        "employment": pd.DataFrame(employment, columns=["email", "job_family", "start_date"]),
    }


def load(incident: str) -> tuple[dict[str, pd.DataFrame], dict[str, dt.datetime]]:
    """This morning's extracts and when each one arrived."""
    frames = generate()
    arrived = {
        "enrollments": NOW - dt.timedelta(hours=2),
        "attendance": NOW - dt.timedelta(hours=3),
        "clearinghouse": NOW - dt.timedelta(days=12),
        "employment": NOW - dt.timedelta(days=2),
    }
    if incident == "attendance":
        a = frames["attendance"]
        frames["attendance"] = a[a.session_date < NOW.date() - dt.timedelta(days=6)]
        arrived["attendance"] = NOW - dt.timedelta(days=6)
    elif incident == "schema":
        frames["clearinghouse"] = frames["clearinghouse"].rename(columns={"birth_date": "date_of_birth"})
    elif incident == "duplicates":
        e = frames["enrollments"]
        frames["enrollments"] = pd.concat([e, e.head(180)], ignore_index=True)
    elif incident != "none":
        raise ValueError(incident)
    return frames, arrived
