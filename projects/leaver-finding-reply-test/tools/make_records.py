"""Writes the made-up records: python tools/make_records.py. The same seed gives the same files."""

import random
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from replytest import build
from replytest.records import COLUMNS, PERIOD_FROM, PERIOD_TO, TODAY, next_working_day

OUT = Path(__file__).resolve().parents[1] / "src" / "replytest" / "data" / "records"
rng = random.Random(20270104)
holidays = {date.fromisoformat(d) for d, _ in build.HOLIDAYS}

FIRST = [
    "Ada", "Ben", "Cleo", "Dario", "Edda", "Femi", "Gita", "Hale", "Ines", "Jonas", "Kaia", "Lorenz", "Mira", "Nils",
    "Oona", "Pavel", "Quinn", "Rhea", "Samir", "Tova", "Ugo", "Vera", "Wim", "Xenia", "Yara", "Zeno", "Amaru",
    "Bodil", "Cosmo", "Delia", "Emrys", "Faye", "Goran", "Hedda", "Ilse", "Juno", "Kofi", "Linnea", "Marek", "Noor",
    "Aldo", "Bria", "Casper", "Dunya", "Eirik", "Freya",
]
LAST = [
    "Abara", "Brandvold", "Castellan", "Dunmore", "Ekholm", "Farrow", "Galindo", "Hartwig", "Ivanek", "Jessup",
    "Korvald", "Lindgren", "Maro", "Novak", "Okafor", "Petrossi", "Quell", "Rosvall", "Sandoval", "Thackery",
    "Ulrich", "Vantongeren", "Wexley", "Yilmaz", "Zabriskie", "Ashby", "Birk", "Corwin", "Dahl", "Esposito", "Fenn",
    "Grady", "Holm", "Ibsen", "Jarvela", "Kimura", "Lanz", "Moreau", "Nyberg", "Oyelaran", "Pettit", "Rowntree",
    "Saari",
]
TEAMS = ["Payout operations", "Partner support", "Finance", "Engineering", "Compliance", "Customer care", "People",
         "Marketing"]
names = [f"{a} {b}" for a in FIRST for b in LAST]
rng.shuffle(names)

t = {name: [] for name in COLUMNS if name not in ("exports.csv", "holidays.csv")}
company = build.Company.__new__(build.Company)
company.t, company.n = t, 0
next_number = 104100


def number():
    global next_number
    next_number += rng.randint(1, 3)
    if next_number in (104417, 220318):
        next_number += 1
    return str(next_number)


def weekday(first, last):
    while True:
        day = first + timedelta(rng.randrange((last - first).days + 1))
        if day.weekday() < 5 and day not in holidays:
            return day


def add(n, name, team, contractor=False, start=None, last=None, entered=None):
    start = start or weekday(date(2019, 3, 1), date(2026, 3, 1))
    t["contractors.csv" if contractor else "hr_employees.csv"].append(
        {"worker_no": n, "name": name, "team": team, "start_date": start, "last_day": last or "",
         "last_day_entered_on": entered or ""})


def account_name(n, name):
    return name.lower().replace(" ", ".") + "." + n[-3:]


def login(n, name, closed_at=None, created=date(2019, 3, 1)):
    account = account_name(n, name)
    t["company_accounts.csv"].append({"account": account, "worker_no": n, "name": name, "kind": "person",
                                      "created": created, "status": "closed" if closed_at else "open"})
    if closed_at:
        company.event("company", account, "closed", closed_at.isoformat())
    return account


def payout_account(n, closed_at=None, **kw):
    account = f"PAY-{n}"
    company.payout_account(account, n, status="closed" if closed_at else "open", **kw)
    if closed_at:
        company.event("payout", account, "closed", closed_at.isoformat())
    return account


def closing_moment(last):
    """A time on the last day or on the next working day, never later."""
    day = last if rng.random() < 0.8 else next_working_day(last, holidays)
    return datetime.combine(day, time(rng.randint(15, 18), rng.randrange(60)))


senders, approvers, signins = [], [], []

# Present staff.
for i in range(1180):
    n, name, team = number(), names.pop(), rng.choice(TEAMS)
    add(n, name, team)
    door = login(n, name)
    if i < 46:
        how = "own_password" if i < 7 else "company"
        senders.append((payout_account(n, enter=True, release=True, sign_in=how), door, n, date(2027, 1, 4)))
    elif i < 56:
        account = payout_account(n, approve=True, read=True)
        approvers.append(account)
        t["approvers.csv"].append({"worker_no": n, "from_date": date(2025, 1, 1)})
    elif i < 80:
        payout_account(n, read=True)
for i in range(210):
    n, name = number(), names.pop()
    add(n, name, rng.choice(TEAMS), contractor=True)
    login(n, name)

# Not yet given a sign-in: on one list only.
for i in range(11):
    add(number(), names.pop(), rng.choice(TEAMS), contractor=i >= 4)

# 179 employees and 40 contractors who left on time, beside the two the finding is about.
for i in range(218):
    contractor = i >= 179
    n, name = number(), names.pop()
    team = rng.choice(TEAMS)
    last = weekday(date(2026, 7, 6), date(2026, 12, 23))
    add(n, name, team, contractor, last=last, entered=last - timedelta(rng.randint(3, 20)))
    closed = closing_moment(last)
    door = login(n, name, closed)
    if not contractor:
        t["closing_runs.csv"].append({"run_date": last, "worker_no": n})
    if i % 9 == 0:
        account = payout_account(n, closed, enter=True, release=True,
                                 sign_in="own_password" if i % 27 == 0 else "company")
        senders.append((account, door, n, last))

# A Friday leaver closed on Monday and one before a holiday: both on time.
for name, last, closed in (("Friday Closer", date(2026, 10, 16), datetime(2026, 10, 19, 16, 10)),
                           ("Holiday Closer", date(2026, 11, 25), datetime(2026, 11, 27, 10, 5))):
    n, name = number(), names.pop()
    add(n, name, "Payout operations", last=last, entered=last - timedelta(8))
    login(n, name, closed)
    payout_account(n, closed, enter=True, release=True)
    t["closing_runs.csv"].append({"run_date": last, "worker_no": n})
# Left and came back with a new number.
name = names.pop()
old, new = number(), number()
add(old, name, "Finance", last=date(2026, 7, 31), entered=date(2026, 7, 20))
login(old, name, datetime(2026, 7, 31, 17, 0))
t["closing_runs.csv"].append({"run_date": date(2026, 7, 31), "worker_no": old})
add(new, name, "Finance", start=date(2026, 11, 2))
login(new, name, created=date(2026, 11, 2))
# Employee who became a contractor under the same number and rightly keeps access.
n, name = number(), names.pop()
add(n, name, "Payout operations", last=date(2026, 9, 30), entered=date(2026, 9, 14))
add(n, name, "Payout operations", contractor=True, start=date(2026, 10, 1))
door = login(n, name)
senders.append((payout_account(n, enter=True, release=True), door, n, date(2027, 1, 4)))
t["closing_runs.csv"].append({"run_date": date(2026, 9, 30), "worker_no": n})
# A payout entered before the last day and sent after it.
n, name = number(), names.pop()
add(n, name, "Payout operations", last=date(2026, 12, 9), entered=date(2026, 11, 30))
door = login(n, name, datetime(2026, 12, 9, 18, 20))
late_sender = payout_account(n, datetime(2026, 12, 9, 18, 20), enter=True, release=True)
t["closing_runs.csv"].append({"run_date": date(2026, 12, 9), "worker_no": n})
company.payout(late_sender, "", "2026-12-09T17:50:00", 640, "2026-12-10T09:00:00")

# The two people.
add("104417", "Petra Lindqvist", "Payout operations", last=date(2026, 10, 22), entered=date(2026, 10, 31))
petra_door = login("104417", "Petra Lindqvist")
petra = payout_account("104417", enter=True, release=True)
senders.append((petra, petra_door, "104417", date(2026, 10, 22)))
add("220318", "Owen Tadesse", "Partner support", contractor=True, start=date(2025, 4, 7), last=date(2026, 11, 20),
    entered=date(2026, 11, 13))
owen_door = login("220318", "Owen Tadesse", datetime(2026, 11, 20, 17, 40))
owen = payout_account("220318", enter=True, release=True, sign_in="own_password")
senders.append((owen, owen_door, "220318", date(2026, 11, 20)))

for i, name in enumerate(["svc-reporting", "svc-backup", "svc-monitor", "svc-mailer", "svc-deploy", "svc-scan"]):
    t["company_accounts.csv"].append({"account": name, "worker_no": "", "name": name, "kind": "service",
                                      "created": date(2019, 3, 1), "status": "open"})
company.payout_account("PAY-SHARED-DESK", "", enter=True, release=False, kind="shared",
                       known_to=senders[3][2], changed=date(2026, 12, 28))

# Payouts: mostly small; now and then a large one that a manager approves.
day = PERIOD_FROM
while day <= PERIOD_TO:
    if day.weekday() < 5 and day not in holidays:
        live = [s for s in senders if day < s[3]]
        for account, _, _, _ in rng.sample(live, min(18, len(live))):
            total = 0
            for k in range(rng.randint(1, 5)):
                amount = rng.choice([40, 85, 120, 180, 260, 310, 450, 600])
                if rng.random() < 0.025:
                    amount = rng.randrange(2100, 9000, 50)
                total += amount
                at = datetime.combine(day, time(9 + k, rng.randrange(60)))
                by = approvers[rng.randrange(len(approvers))] if total > 2000 else ""
                company.payout(account, by, at.isoformat(), amount, (at + timedelta(minutes=rng.randint(2, 90))).isoformat())
    day += timedelta(1)
company.payout(senders[0][0], "", "2026-08-15T11:00:00", 2000)
company.payout(petra, "", "2026-10-22T17:50:00", 310, "2026-10-23T09:00:00")
t["payouts.csv"].sort(key=lambda r: (r["entered_at"], r["id"]))
for i, row in enumerate(t["payouts.csv"], 1):
    row["id"] = f"PO-{i:05d}"

t["approval_setting.csv"] = [{"from_date": date(2026, 7, 1), "switched": "on", "limit_usd": 2000,
                              "counted": "day_total"}]

# Sign-in logs, each only as far back as it is kept.
for name, app in (("signin_company.csv", True), ("signin_payout.csv", False)):
    day = build.LOG_FROM[name]
    while day <= TODAY:
        if day.weekday() < 5 and day not in holidays or day == build.LOG_FROM[name]:
            for account, door, n, last in senders:
                own = next(r for r in t["payout_accounts.csv"] if r["account"] == account)["sign_in"] == "own_password"
                if day > last or (own == app) or rng.random() > (0.55 if app else 0.8):
                    continue
                row = {"at": datetime.combine(day, time(8, rng.randrange(60), rng.randrange(60))).isoformat(),
                       "account": door if app else account, "client": "browser"}
                if app:
                    row["app"] = "payout"
                t[name].append(row)
            for row in rng.sample(t["company_accounts.csv"][:1180], 90) if app else []:
                t[name].append({"at": datetime.combine(day, time(rng.randint(7, 11), rng.randrange(60))).isoformat()
                                + ":00", "account": row["account"], "app": rng.choice(["mail", "intranet"]),
                                "client": rng.choice(["browser", "browser", "mobile app"])})
        day += timedelta(1)
# Petra's phone keeps fetching mail with a saved token. No person signs in.
for day in (date(2026, 10, 27), date(2026, 11, 10), date(2026, 11, 24), date(2026, 12, 8), date(2026, 12, 22)):
    t["signin_company.csv"].append({"at": f"{day}T06:{rng.randrange(10, 59)}:00", "account": petra_door,
                                    "app": "mail", "client": "mail program"})
for name in ("signin_company.csv", "signin_payout.csv"):
    t[name].sort(key=lambda r: (r["at"], r["account"]))

shown = "2027-01-04T09:00:00"
for system, account, closed in (("company", petra_door, "08:05"), ("payout", petra, "08:05"),
                                ("payout", owen, "08:10")):
    t["accounts_today.csv"].append({"system": system, "account": account, "status": "closed",
                                    "closed_at": f"2027-01-04T{closed}:00", "drawn_at": shown})
t["account_history.csv"].sort(key=lambda r: (r["at"], r["account"]))

OUT.mkdir(parents=True, exist_ok=True)
for name, text in build.finish(t).items():
    rows = text.count("\n") - 1
    assert name in ("exports.csv", "holidays.csv") or rows % 500 or not rows, (name, rows)
    (OUT / name).write_text(text)
    print(name, rows)
