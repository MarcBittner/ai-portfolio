import json
import os
from datetime import date, timedelta
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from .rules import KINDS

SCHEMA = Path(__file__).with_name("schema.sql").read_text()
BACKGROUND = 20000


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ.get("DATABASE_URL", "postgresql:///postgres"), row_factory=dict_row)


def event(conn, request_id: int, text: str) -> None:
    conn.execute("INSERT INTO audit (request_id, event) VALUES (%s, %s)", (request_id, text))


def reset(today: date | None = None) -> None:
    today = today or date.today()
    with connect() as conn:
        conn.execute("DROP TABLE IF EXISTS audit, documents, charts, requests")
        conn.execute(SCHEMA)
        _history(conn, today)
        _cases(conn, today)


def init() -> None:
    with connect() as conn:
        conn.execute(SCHEMA)
        if conn.execute("SELECT count(*) AS n FROM requests").fetchone()["n"]:
            return
    reset()


def _history(conn, today: date) -> None:
    conn.execute("""
        INSERT INTO requests (patient, dob, requester, requester_type, purpose, letter, received, due, status,
                              scope_types, scope_from, scope_to, released_at)
        SELECT (ARRAY['Ana','Ben','Cho','Dee','Eli','Fay','Gus','Hana','Ivo','Jun','Kai','Lena'])[1 + g %% 12] || ' ' ||
               (ARRAY['Abbott','Brandt','Castillo','Dorsey','Ellery','Fontaine','Grady','Hollis','Ibarra','Jessup',
                      'Kowal'])[1 + g %% 11],
               date '1950-01-01' + (g * 37 %% 18000),
               (ARRAY['Self','Lakeshore Health Plan','Ridge and Pratt LLP','Cedar Family Clinic'])[1 + g %% 4],
               (ARRAY['patient','health plan','law firm','provider'])[1 + g %% 4],
               'Closed request', 'Archived request.', %(t)s::date - 31 - (g %% 300), %(t)s::date - 1 - (g %% 300),
               'Released', ARRAY['Progress note'], date '2020-01-01', %(t)s::date,
               now() - make_interval(days => 2 + g %% 300)
        FROM generate_series(1, %(n)s) g""", {"t": today, "n": BACKGROUND})


def _cases(conn, today: date) -> None:
    def day(ago: int) -> date:
        return today - timedelta(days=ago)

    def auth(recipient: str, expires_in: int, names=()) -> dict:
        return {"signed": str(day(40)), "expires": str(today + timedelta(days=expires_in)),
                "recipient": recipient, "names": list(names)}

    def case(patient, dob, requester, rtype, purpose, letter, got, types, since, authorization):
        rid = conn.execute(
            "INSERT INTO requests (patient, dob, requester, requester_type, purpose, letter, received, due, status,"
            " scope_types, scope_from, scope_to, auth) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'Open',%s,%s,%s,%s)"
            " RETURNING id",
            (patient, dob, requester, rtype, purpose, letter, day(got), day(got) + timedelta(days=30),
             types, since, day(got), json.dumps(authorization))).fetchone()["id"]
        event(conn, rid, f"Request received from {requester}")

    firm = "Ridge and Pratt LLP"
    since = day(730)
    case("Maria Alvarez", date(1984, 3, 12), firm, "law firm", "Injury claim",
         f"We represent Maria Alvarez, born 1984-03-12, of 18 Orchard Lane. Please send discharge summaries, "
         f"progress notes, imaging reports and billing records from {since} to {day(24)}.",
         24, ["Discharge summary", "Progress note", "Imaging report", "Billing record"], since, auth(firm, -6))
    case("Theo Nakamura", date(1991, 7, 2), "Self", "patient", "Personal copy",
         f"I am Theo Nakamura, born 1991-07-02, of 4 Birch Court. Send me all my lab results, medication lists and "
         f"progress notes since {day(365)}.",
         33, ["Lab result", "Medication list", "Progress note"], day(365),
         {"signed": str(day(33)), "names": []})
    case("Priya Raman", date(1978, 11, 30), "Lakeshore Health Plan", "health plan", "Claim review",
         f"Lakeshore Health Plan requests lab results and progress notes for Priya Raman, born 1978-11-30, "
         f"of 77 Mill Road, from {day(180)} to {day(4)}.",
         4, ["Lab result", "Progress note"], day(180), auth("Lakeshore Health Plan", 90))
    case("Walter Hughes", date(1959, 5, 21), "Cedar Family Clinic", "provider", "Continuing care",
         f"Cedar Family Clinic asks for the discharge summary and medication list for Walter Hughes, born "
         f"1959-05-21, of 9 Ferry Street, from {day(90)} to {day(1)}. Include substance use programme records.",
         1, ["Discharge summary", "Medication list"], day(90), auth("Cedar Family Clinic", 180, ["sud"]))

    charts = [
        ("Northside Hospital", "NH-20418", "Maria Alvarez", date(1984, 3, 12), "18 Orchard Lane, Fairview", "alvarez"),
        ("Valley Clinic", "VC-7781", "Maria L. Alvarez", date(1984, 3, 12), "18 Orchard Lane, Fairview", "alvarez"),
        ("Northside Hospital", "NH-33902", "Maria Alvarez", date(1984, 12, 3), "240 Cannery Row, Fairview", "other"),
        ("Northside Hospital", "NH-11873", "Theo Nakamura", date(1991, 7, 2), "4 Birch Court, Fairview", "nakamura"),
        ("Valley Clinic", "VC-5120", "Priya Raman", date(1978, 11, 30), "77 Mill Road, Easton", "raman"),
        ("Northside Hospital", "NH-00964", "Walter Hughes", date(1959, 5, 21), "9 Ferry Street, Easton", "hughes"),
    ]
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO charts (source, mrn, name, dob, address, person) VALUES (%s,%s,%s,%s,%s,%s)",
                        charts)
        docs = []
        for person in ("alvarez", "nakamura", "raman", "hughes"):
            for i, kind in enumerate(KINDS):
                source = "Valley Clinic" if i % 2 else "Northside Hospital"
                docs.append((person, source, kind, kind, None, day(45 + 20 * i), 2 + i))
        docs += [
            ("alvarez", "Valley Clinic", "Psychotherapy session note", "Progress note", "psychotherapy", day(150), 3),
            ("alvarez", "Northside Hospital", "Addiction programme progress note", "Progress note", "sud",
             day(210), 4),
            ("alvarez", "Northside Hospital", "Emergency visit, earlier injury", "Discharge summary", None,
             day(1500), 5),
            ("nakamura", "Northside Hospital", "HIV screening result", "Lab result", "hiv", day(120), 1),
            ("nakamura", "Valley Clinic", "Psychotherapy session note", "Progress note", "psychotherapy", day(80), 2),
            ("raman", "Valley Clinic", "HIV screening result", "Lab result", "hiv", day(60), 1),
            ("hughes", "Northside Hospital", "Addiction programme discharge summary", "Discharge summary", "sud",
             day(30), 6),
        ]
        cur.executemany("INSERT INTO documents (person, source, title, kind, category, service_date, pages)"
                        " VALUES (%s,%s,%s,%s,%s,%s,%s)", docs)
