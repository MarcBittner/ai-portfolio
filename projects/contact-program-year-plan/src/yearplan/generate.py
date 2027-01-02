"""Writes the made-up college on the page, and 30 practice colleges each with its true list of work.

The true lists live in data/truth, away from the five record files, so that nothing that reads the
records can see them.
"""

import calendar
import csv
import random
import sys
from datetime import date, timedelta
from pathlib import Path

START = 20270111
PRACTICE = 30
YEARS = (2025, 2026)
ALL = tuple(range(1, 13))
F = "Fundraising contacts program"
A = "Admissions contacts program"
ACCOUNTS = "Accounts program"
NIGHTLY = "Nightly contact copy"
SUPPORT = "Outside support provider"
PREFIX = {"Admissions": "adm", "Fundraising": "fund", "Marketing": "mkt", "Communications": "mkt",
          "Events": "evt", "Registrar": "reg", "Finance": "fin", "Evening courses": "eve"}


def work(program, name, dept, months=ALL, size=6, people=2, listed=True, file_to=None, years=YEARS,
         trace=True, sender=None):
    return {"program": program, "name": name, "dept": dept, "months": tuple(months), "size": size, "people": people,
            "listed": listed, "file_to": file_to, "years": tuple(years), "trace": trace, "sender": sender}


def contact_work():
    return [
        work(F, "Gift records", "Fundraising", size=14, people=3),
        work(F, "Gift receipts", "Fundraising", [1], size=12, listed=False, file_to=ACCOUNTS, sender=SUPPORT),
        work(F, "Donor mailing lists", "Fundraising", [2, 4, 6, 9, 11], size=7),
        work(F, "Alumni vote", "Fundraising", [9], size=15, listed=False),
        work(F, "Pledge reminders", "Fundraising", [3, 9], size=5),
        work(F, "Grant deadlines", "Fundraising", size=3, people=1),
        work(F, "Alumni weekend sign-up", "Events", [10], size=16, listed=False, years=[2025]),
        work(F, "Named bench list", "Fundraising", [4], listed=False, trace=False),
        work(A, "Applicant records", "Admissions", size=20, people=4),
        work(A, "College visit sign-up", "Admissions", [2, 3, 4, 10, 11], size=8),
        work(A, "Offer letters", "Admissions", [3, 4], size=11),
        work(A, "Enquiry answers", "Admissions", size=9, people=3),
        work(A, "Summer music week registration", "Events", [5, 6], size=10, listed=False),
        work(A, "Evening course sign-ups", "Evening courses", [1, 8], size=9),
        work(A, "Newsletter sending", "Marketing", size=6),
        work(A, "Open evening invitations", "Marketing", [10], size=7, listed=False),
    ]


def other_work():
    rows = [
        (ACCOUNTS, "Month-end close", "Finance", ALL), (ACCOUNTS, "Supplier payments", "Finance", ALL),
        (ACCOUNTS, "Year-end books", "Finance", [7]), (ACCOUNTS, "Student fee bills", "Finance", [1, 8]),
        ("Student records program", "Term registration", "Registrar", [1, 8]),
        ("Student records program", "Grade entry", "Registrar", [5, 12]),
        ("Student records program", "Transcripts", "Registrar", ALL),
        ("Online classroom program", "Course pages", "Evening courses", ALL),
        ("Online classroom program", "Course reading lists", "Registrar", [1, 8]),
        ("Bulk mail program", "College news mailing", "Marketing", ALL),
        ("Event ticketing program", "Concert tickets", "Events", [6, 12]),
        ("Event ticketing program", "Public lecture seats", "Events", [3, 10]),
        ("Card payment program", "Fee card payments", "Finance", ALL),
        ("Card payment program", "Ticket card payments", "Events", [6, 12]),
        ("Staff files program", "Shared department files", "Finance", ALL),
        ("Staff files program", "Board papers", "Finance", [2, 5, 9, 11]),
        ("Forms and survey program", "Course feedback", "Evening courses", [5, 12]),
        ("Forms and survey program", "Music week feedback", "Events", [7]),
        ("Forms and survey program", "Applicant survey", "Admissions", [5]),
    ]
    return [work(p, n, d, m, size=5) for p, n, d, m in rows]


def month_end(year, month):
    return date(year, month, calendar.monthrange(year, month)[1])


def contracts(rng):
    """Prices and dates. rng is None for the college on the page."""
    programs = [
        [F, "fundraising", 28800, 9, 1450, 12000, "2027-09-30", "2027-06-30"],
        [A, "admissions", 36600, 14, 1150, 9500, "2027-08-31", "2027-05-31"],
        [ACCOUNTS, "", 18000, 5, 900, 0, "2028-06-30", "2028-03-31"],
        ["Student records program", "", 42000, 12, 800, 0, "2028-06-30", "2028-03-31"],
        ["Online classroom program", "", 14500, 40, 90, 0, "2027-07-31", "2027-04-30"],
        ["Bulk mail program", "", 6200, 4, 300, 0, "2027-11-30", "2027-08-31"],
        ["Event ticketing program", "", 4800, 3, 250, 0, "2028-03-31", "2027-12-31"],
        ["Card payment program", "", 3600, 3, 100, 0, "2028-01-31", "2027-10-31"],
        ["Staff files program", "", 9900, 60, 120, 0, "2027-12-31", "2027-09-30"],
        ["Forms and survey program", "", 2400, 8, 150, 0, "2027-10-31", "2027-07-31"],
    ]
    providers = [
        [SUPPORT, 84000, "2027-06-30", "2027-03-31", 4, NIGHTLY],
        ["Network provider", 22000, "2028-06-30", "2028-03-31", 8, ""],
        ["Website provider", 12500, "2027-12-31", "2027-09-30", 24, ""],
    ]
    if rng:
        for row in programs:
            row[2] = int(round(row[2] * rng.uniform(0.7, 1.35), -2))
        for row in programs[:2]:
            end = month_end(*rng.choice([(2027, 7), (2027, 8), (2027, 9), (2027, 12), (2027, 5), (2028, 3)]))
            say_no = end - timedelta(days=rng.choice([60, 90, 90, 120, 180]))
            if rng.random() < 0.08:
                say_no = date(2026, 12, 31)
            row[6], row[7] = end.isoformat(), say_no.isoformat()
        providers[0][1] = int(round(providers[0][1] * rng.uniform(0.25, 1.3), -2))
    return programs, providers


def practice_work(rng):
    pieces = []
    for w in contact_work():
        if w["name"] not in ("Gift records", "Applicant records") and rng.random() < 0.2:
            continue
        w = dict(w, listed=rng.random() < 0.45, trace=rng.random() > 0.07, size=max(1, w["size"] // rng.choice([1, 1, 2, 6])))
        if len(w["months"]) < 3 and rng.random() < 0.1:
            w["years"] = (2025,)
        pieces.append(w)
    for name, program, dept in [("Volunteer list", F, "Events"), ("Careers talk invitations", A, "Marketing"),
                                ("Former applicant follow-up", A, "Admissions"), ("Sponsor thank-you notes", F, "Marketing")]:
        if rng.random() < 0.5:
            months = sorted(rng.sample(range(1, 13), rng.choice([1, 1, 2])))
            pieces.append(work(program, name, dept, months, size=rng.randint(1, 8), people=1,
                               listed=rng.random() < 0.3, trace=rng.random() > 0.1))
    return pieces + other_work()


def college(rng=None):
    """Returns the five record tables and the true list of work."""
    pieces = practice_work(rng) if rng else contact_work() + other_work()
    r = rng or random.Random(START)
    programs, providers = contracts(rng)
    renamed = rng is None or rng.random() < 0.5
    signins, sent, listed = [], [], []

    def dept_name(dept, year):
        return "Communications" if renamed and dept == "Marketing" and year == 2025 else dept

    def accounts(w):
        first = sum(map(ord, w["name"])) % 3
        return [f"{PREFIX[w['dept']]}-{first + i + 1:02d}" for i in range(w["people"])]

    for w in pieces:
        if w["listed"] and w["trace"]:
            listed.append([w["dept"], w["name"], w["program"], " ".join(map(str, w["months"])), ""])
        if not w["trace"]:
            continue
        for year in w["years"]:
            for month in w["months"]:
                people = accounts(w)
                for i in range(w["people"]):
                    n = w["size"] // w["people"] + (1 if i < w["size"] % w["people"] else 0)
                    if n:
                        signins.append([f"{year}-{month:02d}", w["program"], dept_name(w["dept"], year),
                                        people[i], w["name"], n])
                if w["file_to"]:
                    sent.append([f"{year}-{month:02d}", w["name"], w["program"], w["file_to"],
                                 w["sender"] or w["dept"], 1, f"{year}-{month:02d}-20"])

    for year in YEARS:
        for month in ALL:
            stamp, days = f"{year}-{month:02d}", calendar.monthrange(year, month)[1]
            sent.append([stamp, NIGHTLY, A, F, SUPPORT, days, f"{stamp}-{days}"])
            for program in (A, F):
                signins.append([stamp, program, "", "svc-nightly", "", days])

    # One person who also works for a second department.
    for month in (2, 3, 4):
        signins.append([f"2026-{month:02d}", A, "Admissions", "evt-02", "Applicant records", 3])
    # Sign-ins that are only a password change.
    for i in range(6):
        program, dept = r.choice([(F, "Finance"), (A, "Registrar"), (F, "Evening courses")])
        signins.append([f"2026-{r.randint(1, 12):02d}", program, dept, f"{PREFIX[dept]}-{10 + i}", "password change", 1])

    ended = (F, "Phone appeal list", "Fundraising")
    listed.append([ended[2], ended[1], ended[0], "11", "2025-01"])
    signins.append(["2025-01", F, "Fundraising", "fund-02", ended[1], 2])

    strays = ["Report builder", "Import tool", "Dashboard setup", "Duplicate check", "Template library"]
    for name in r.sample(strays, 2 if rng is None else r.randint(0, 4)):
        program, dept = r.choice([(F, "Fundraising"), (A, "Admissions"), (A, "Marketing")])
        size = r.choice([1, 1, 2, 2, 7]) if rng else r.choice([1, 2])
        signins.append([f"2026-{r.randint(1, 12):02d}", program, dept, f"{PREFIX[dept]}-03", name, size])
    # A list that was not kept up: the work stopped and nobody wrote that down.
    if rng and rng.random() < 0.3:
        listed.append(["Marketing", "Printed brochure requests", A, "9", ""])

    rows_p = []
    for name, price, end, say_no, hours, runs in providers:
        for year in YEARS:
            for month in ALL:
                late = r.random() < (0.35 if name == SUPPORT else 0.08)
                kept = hours + r.randint(1, 5) if late else max(1, hours - r.randint(0, 2))
                rows_p.append([name, f"{year}-{month:02d}", hours, kept, price, end, say_no, runs])

    tables = {
        "programs": (["program", "contacts_for", "yearly_price", "people_paid_for", "price_per_extra_person",
                      "cost_to_move_in", "contract_end", "last_day_to_say_no"], programs),
        "providers": (["provider", "month", "promised_answer_hours", "kept_answer_hours", "yearly_price",
                       "contract_end", "last_day_to_say_no", "runs_file"], rows_p),
        "signins": (["month", "program", "department", "account", "part_used", "sign_ins"], sorted(signins)),
        "files_sent": (["month", "file", "from_program", "to_program", "sent_by", "runs", "last_run"], sorted(sent)),
        "work_lists": (["department", "work", "program", "months", "ended"], sorted(listed)),
    }
    truth = [[w["dept"], w["program"], w["name"], " ".join(map(str, w["months"]))] for w in pieces]
    return tables, (["department", "program", "work", "months"], sorted(truth))


def write(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        out = csv.writer(fh, lineterminator="\n")
        out.writerow(header)
        out.writerows(rows)


def main(target, count=PRACTICE):
    target = Path(target)
    for number in range(count + 1):
        tables, truth = college(random.Random(START + number) if number else None)
        folder = target / "practice" / f"{number:02d}" if number else target / "college"
        for name, (header, rows) in tables.items():
            write(folder / f"{name}.csv", header, rows)
        write(target / "truth" / (f"{number:02d}.csv" if number else "college.csv"), *truth)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "data")
