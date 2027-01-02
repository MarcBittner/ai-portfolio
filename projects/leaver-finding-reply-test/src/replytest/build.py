"""Turns the facts of a situation into the same exports the page reads. Also used to make the sample records."""

import csv
import io
from datetime import date, datetime, time, timedelta

from replytest.records import COLUMNS, PERIOD_FROM, PERIOD_TO, TODAY

HOLIDAYS = [("2026-07-03", "Independence Day, observed"), ("2026-09-07", "Labor Day"),
            ("2026-11-26", "Thanksgiving"), ("2026-12-25", "Christmas"), ("2027-01-01", "New Year's Day")]
LOG_FROM = {"signin_company.csv": TODAY - timedelta(days=90), "signin_payout.csv": TODAY - timedelta(days=30)}


def write(name, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    columns = COLUMNS[name].split()
    writer.writerow(columns)
    for row in rows:
        writer.writerow([row.get(c, "") for c in columns])
    return out.getvalue()


def manifest(tables):
    rows = []
    for name in COLUMNS:
        if name in ("exports.csv", "holidays.csv") or name not in tables:
            continue
        rows.append({"file": name, "drawn_on": str(PERIOD_TO + timedelta(1)),
                     "covers_from": str(LOG_FROM.get(name, PERIOD_FROM)), "covers_to": str(PERIOD_TO),
                     "rows": len(tables[name])})
    # The logs and account lists were drawn this morning, before the test.
    # Logs are kept for a number of days counted back from the morning of the test, so they are drawn then.
    for row in rows:
        if row["file"] in LOG_FROM or row["file"] == "accounts_today.csv":
            row["drawn_on"] = row["covers_to"] = str(TODAY)
    return rows


def finish(tables):
    files = {name: write(name, rows) for name, rows in tables.items()}
    files["exports.csv"] = write("exports.csv", manifest(tables))
    files["holidays.csv"] = write("holidays.csv", [{"date": d, "name": n} for d, n in HOLIDAYS])
    return files


def _at(day, clock):
    return f"{day}T{clock}"


class Company:
    """A small company: one present manager, one present sender, and whoever the situation adds."""

    def __init__(self):
        self.t = {name: [] for name in COLUMNS if name not in ("exports.csv", "holidays.csv")}
        self.n = 0
        self.worker("W1", "Pat Present")
        self.worker("W2", "Max Manager")
        self.worker("W4", "Cy Contractor", contractor=True)
        self.login("W1", "Pat Present", "c-W1")
        self.login("W2", "Max Manager", "c-W2")
        self.payout_account("p-W1", "W1", enter=True, release=True)
        self.payout_account("p-W2", "W2", approve=True)
        self.t["approvers.csv"].append({"worker_no": "W2", "from_date": "2025-01-01"})
        # Every list needs a row, and every log must reach back as far as it says it does.
        for name, account in (("signin_company.csv", "c-W1"), ("signin_payout.csv", "p-W1")):
            self.t[name].append({"at": _at(LOG_FROM[name], "08:00:00"), "account": account,
                                 "app": "payout", "client": "browser"})
        self.t["closing_runs.csv"].append({"run_date": "2026-07-01", "worker_no": "W0"})
        self.t["account_history.csv"] = []
        self.payout("p-W1", "p-W2", "2026-08-03T10:00:00", 4000)
        self.t["accounts_today.csv"].append({"system": "company", "account": "c-W1", "status": "open",
                                             "drawn_at": _at(TODAY, "09:00:00")})

    def worker(self, number, name, contractor=False, last_day="", entered="", start="2024-03-01"):
        self.t["contractors.csv" if contractor else "hr_employees.csv"].append(
            {"worker_no": number, "name": name, "team": "Payout operations", "start_date": start,
             "last_day": last_day, "last_day_entered_on": entered})

    def login(self, number, name, account, status="open"):
        self.t["company_accounts.csv"].append({"account": account, "worker_no": number, "name": name,
                                               "kind": "person", "created": "2024-03-01", "status": status})

    def payout_account(self, account, number, enter=False, release=False, approve=False, read=False, cap=25000,
                       sign_in="company", status="open", kind="person", known_to="", changed=""):
        flag = {True: "yes", False: "no"}
        self.t["payout_accounts.csv"].append(
            {"account": account, "worker_no": number, "kind": kind, "sign_in": sign_in, "can_enter": flag[enter],
             "can_release_own": flag[release], "can_approve": flag[approve], "can_read_customers": flag[read],
             "daily_cap_usd": cap, "created": "2024-03-01", "status": status, "known_to": known_to,
             "password_changed_on": changed})

    def event(self, system, account, event, at):
        at = at if len(at) > 16 else at + ":00"
        self.t["account_history.csv"].append({"system": system, "account": account, "event": event, "at": at})

    def payout(self, by, approved_by, entered_at, amount, sent_at=""):
        self.n += 1
        self.t["payouts.csv"].append({"id": f"PO-{self.n:05d}", "entered_at": entered_at, "entered_by": by,
                                      "approved_by": approved_by, "sent_at": sent_at or entered_at,
                                      "amount_usd": amount})


def files(facts):
    c = Company()
    approval = facts.get("approval", "")
    today = c.t["accounts_today.csv"]
    for index, person in enumerate(facts["people"], start=1):
        number, name = f"L{index}", f"Leaver {index}"
        last = date.fromisoformat(person["last_day"])
        contractor = person.get("contractor", False)
        c.worker(number, name, contractor, last, last)
        if not contractor:
            c.t["closing_runs.csv"].append({"run_date": last, "worker_no": number})
        if person.get("moved_to_contractor"):
            c.worker(number, name, True, start=person["moved_to_contractor"])
        if person.get("came_back"):
            c.worker(f"{number}N", name, start=person["came_back"])
            c.login(f"{number}N", name, f"c-{number}N")
            c.payout_account(f"p-{number}N", f"{number}N", enter=True, release=True)
        door = f"c-{number}"
        accounts = person["accounts"]
        own = all(a["sign_in"] == "own" for a in accounts)
        closed = [a.get("closed") for a in accounts]
        # The company sign-in ends with the accounts it opens; a separate password leaves it to the leaver process.
        if person.get("moved_to_contractor"):
            door_closed, door_status = None, "open"
        elif own:
            door_closed, door_status = _at(last, "17:40"), "closed"
        elif all(closed) and not any(a.get("reopened") for a in accounts):
            door_closed, door_status = closed[0], "closed"
        else:
            door_closed, door_status = None, "open"
        c.login(number, name, door, door_status)
        if door_closed:
            c.event("company", door, "closed", door_closed)
        for which, a in enumerate(accounts, start=1):
            account = f"p-{number}-{which}"
            rights = {"enter": a["send"] or a.get("enter", False), "release": a["send"], "approve": a["approve"],
                      "read": a["read"]}
            if not any(rights.values()):
                continue
            status = "closed" if a.get("closed") and not a.get("reopened") else "open"
            c.payout_account(account, number, cap=a["cap"], status=status,
                             sign_in="own_password" if a["sign_in"] == "own" else "company", **rights)
            if a.get("closed"):
                c.event("payout", account, "closed", a["closed"])
            if a.get("reopened"):
                c.event("payout", account, "reopened", a["reopened"])
            if a["approve"]:
                c.t["approvers.csv"].append({"worker_no": number, "from_date": "2025-01-01", "to_date": last})
            shown = _at(TODAY, "08:05:00")
            today.append({"system": "payout", "account": account, "status": "closed",
                          "closed_at": shown if status == "open" else "", "drawn_at": _at(TODAY, "09:00:00")})
        today.append({"system": "company", "account": door, "status": "closed",
                      "closed_at": _at(TODAY, "08:05:00") if door_status == "open" else "",
                      "drawn_at": _at(TODAY, "09:00:00")})
        if person.get("mail_sign_in"):
            c.t["signin_company.csv"].append({"at": person["mail_sign_in"] + ":00", "account": door, "app": "mail",
                                              "client": "mail program"})
        if person.get("person_sign_in"):
            c.t["signin_company.csv"].append({"at": person["person_sign_in"] + ":00", "account": door,
                                              "app": "payout", "client": "browser"})
        if person.get("payout"):
            entered, sent = person["payout"]
            c.payout(f"p-{number}-1", "", entered + ":00", 500, sent + ":00")
    _approval(c, approval, facts)
    if facts.get("shared"):
        c.payout_account("p-SHARED", "", enter=True, release=True, kind="shared", known_to="L1", changed="2026-02-01")
    damage = facts.get("damage")
    if damage == "round_rows":
        have = len(c.t["contractors.csv"])
        for i in range(2000 - have):
            c.worker(f"C{i}", f"Contractor {i}", True)
    out = finish(c.t)
    if damage == "old_export":
        out["exports.csv"] = out["exports.csv"].replace(f"payout_accounts.csv,{PERIOD_TO + timedelta(1)}", "payout_accounts.csv,2026-10-31")
    return out


def _approval(c, approval, facts):
    setting = c.t["approval_setting.csv"]
    base = {"from_date": "2026-07-01", "switched": "on", "limit_usd": 2000, "counted": "day_total"}
    if approval == "never":
        setting.append({**base, "switched": "off"})
    elif approval == "off_six_days":
        setting.extend([{**base, "to_date": "2026-11-08"},
                        {**base, "from_date": "2026-11-09", "to_date": "2026-11-14", "switched": "off"},
                        {**base, "from_date": "2026-11-15"}])
    elif approval == "each":
        setting.append({**base, "counted": "each_payout"})
    else:
        setting.append(base)
    if approval == "self_approved":
        c.payout_account("p-W1b", "W1", approve=True)
        c.t["approvers.csv"].append({"worker_no": "W1", "from_date": "2025-01-01"})
        c.payout("p-W1", "p-W1b", "2026-08-12T11:00:00", 9000)
    if approval == "approver_left":
        c.worker("W3", "Lee Leftmanager", last_day="2026-09-04", entered="2026-09-04")
        c.login("W3", "Lee Leftmanager", "c-W3", "closed")
        c.event("company", "c-W3", "closed", "2026-09-04T17:00")
        c.payout_account("p-W3", "W3", approve=True, status="closed")
        c.event("payout", "p-W3", "closed", "2026-09-04T17:00")
        c.t["approvers.csv"].append({"worker_no": "W3", "from_date": "2025-01-01"})
        c.payout("p-W1", "p-W3", "2026-09-11T11:00:00", 9000)
    if facts.get("extra_payout"):
        c.payout("p-W1", "", "2026-10-05T11:00:00", facts["extra_payout"])
    if facts.get("many_small"):
        for hour in range(9, 15):
            c.payout("p-W1", "", datetime.combine(date(2026, 10, 6), time(hour)).isoformat(), 900)
