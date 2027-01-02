"""Reads the exports and says what is wrong with them before anything is concluded from them."""

import csv
import io
from datetime import date, datetime, timedelta

PERIOD_FROM = date(2026, 7, 1)
PERIOD_TO = date(2026, 12, 31)
TODAY = date(2027, 1, 4)
ROUND = 500

PEOPLE = "worker_no name team start_date last_day last_day_entered_on"
COLUMNS = {
    "exports.csv": "file drawn_on covers_from covers_to rows",
    "hr_employees.csv": PEOPLE,
    "contractors.csv": PEOPLE,
    "company_accounts.csv": "account worker_no name kind created status",
    "payout_accounts.csv": "account worker_no kind sign_in can_enter can_release_own can_approve "
    "can_read_customers daily_cap_usd created status known_to password_changed_on",
    "account_history.csv": "system account event at",
    "closing_runs.csv": "run_date worker_no",
    "signin_company.csv": "at account app client",
    "signin_payout.csv": "at account client",
    "payouts.csv": "id entered_at entered_by approved_by sent_at amount_usd",
    "approval_setting.csv": "from_date to_date switched limit_usd counted",
    "approvers.csv": "worker_no from_date to_date",
    "holidays.csv": "date name",
    "accounts_today.csv": "system account status closed_at drawn_at",
}
# Which answer a broken file spoils. "people" blocks the rating; the others only what they are used to prove.
ROLE = {
    "payouts.csv": "control",
    "approval_setting.csv": "control",
    "approvers.csv": "control",
    "signin_company.csv": "use",
    "signin_payout.csv": "use",
    "accounts_today.csv": "today",
}
DATES = {"start_date", "last_day", "last_day_entered_on", "created", "from_date", "to_date", "date", "run_date",
         "password_changed_on", "drawn_on", "covers_from", "covers_to"}
TIMES = {"at", "entered_at", "sent_at", "closed_at", "drawn_at"}
REQUIRED = {"worker_no", "account", "name", "file", "id", "event", "system", "date", "from_date", "switched",
            "entered_at", "entered_by", "amount_usd"}
EMPTY_OK = {"accounts_today.csv", "account_history.csv"}
LABEL = {
    "exports.csv": "the list of exports",
    "hr_employees.csv": "the HR list",
    "contractors.csv": "the contractor list",
    "company_accounts.csv": "the company sign-in list",
    "payout_accounts.csv": "the payout system's account list",
    "account_history.csv": "the account history",
    "closing_runs.csv": "the closing run log",
    "signin_company.csv": "the company sign-in log",
    "signin_payout.csv": "the payout sign-in log",
    "payouts.csv": "the payout records",
    "approval_setting.csv": "the history of the approval setting",
    "approvers.csv": "the list of managers",
    "holidays.csv": "the holiday list",
    "accounts_today.csv": "today's account list",
}


def parse(text):
    return list(csv.reader(io.StringIO(text)))


def load(files):
    """files: name -> CSV text. Returns (tables, problems)."""
    tables, problems = {}, []

    def bad(name, text, role=None):
        entry = {"file": name, "role": role or ROLE.get(name, "people"), "text": text}
        if entry not in problems:
            problems.append(entry)

    for name, columns in COLUMNS.items():
        columns = columns.split()
        tables[name] = []
        label = LABEL[name][0].upper() + LABEL[name][1:]
        if name not in files or not files[name].strip():
            bad(name, f"Missing or empty: {LABEL[name]}.")
            continue
        header, *rows = parse(files[name])
        if header != columns:
            bad(name, f"{label} does not have the expected columns.")
            continue
        if not rows and name not in EMPTY_OK:
            bad(name, f"No rows at all in {LABEL[name]}.")
        for line, values in enumerate(rows, start=2):
            if len(values) != len(columns):
                bad(name, f"{label} has a broken row at line {line}.")
                continue
            row = dict(zip(columns, values))
            row["_line"] = line
            try:
                for key in columns:
                    value = row[key]
                    if not value:
                        if key in REQUIRED and not (key == "worker_no" and name in ("payout_accounts.csv",
                                                                                   "company_accounts.csv")):
                            raise ValueError
                    elif key in DATES:
                        row[key] = date.fromisoformat(value)
                    elif key in TIMES:
                        row[key] = datetime.fromisoformat(value)
                    elif key in ("daily_cap_usd", "limit_usd", "amount_usd"):
                        row[key] = int(value)
                    elif key.startswith("can_") and value not in ("yes", "no"):
                        raise ValueError
            except ValueError:
                bad(name, f"{label} has a value that cannot be read at line {line}.")
                continue
            tables[name].append(row)
    _completeness(files, tables, bad)
    return tables, problems


def _completeness(files, tables, bad):
    manifest = {row["file"]: row for row in tables["exports.csv"]}
    for name in COLUMNS:
        if name in ("exports.csv", "holidays.csv") or name not in files or not files[name].strip():
            continue
        label = LABEL[name][0].upper() + LABEL[name][1:]
        stated = manifest.get(name)
        if not stated:
            bad(name, f"{label} has no export record, so nobody can say it is complete.")
            continue
        found = max(len(parse(files[name])) - 1, 0)
        if str(found) != stated["rows"]:
            bad(name, f"{label} has {found:,} rows but the system said {stated['rows']} when it was exported.")
        if found and found % ROUND == 0:
            bad(name, f"{label} ends at exactly {found:,} rows, which looks like an export limit.")
        if name != "accounts_today.csv" and (not stated["drawn_on"] or stated["drawn_on"] < PERIOD_TO):
            bad(name, f"{label} was exported before the end of the period.")
        dated = name in ("hr_employees.csv", "contractors.csv", "payouts.csv", "account_history.csv",
                         "closing_runs.csv", "approval_setting.csv")
        if dated and (not stated["covers_from"] or stated["covers_from"] > PERIOD_FROM):
            bad(name, f"{label} starts after July 1.")
    for name in ("signin_company.csv", "signin_payout.csv"):
        stated = manifest.get(name, {}).get("covers_from")
        first = min((row["at"].date() for row in tables[name]), default=None)
        if stated and first and first > stated + timedelta(days=7):
            bad(name, f"{LABEL[name][0].upper()}{LABEL[name][1:]} starts on {first:%B} {first.day}, "
                      "later than the system said when it was exported.")
    if not tables["holidays.csv"]:
        bad("holidays.csv", "The holiday list is missing, so no deadline is certain.")
    _identities(tables, bad)


def _identities(tables, bad):
    names = {}
    for list_name in ("hr_employees.csv", "contractors.csv"):
        seen = set()
        for row in tables[list_name]:
            number = row["worker_no"]
            if number in seen or names.setdefault(number, row["name"]) != row["name"]:
                bad(list_name, f"Worker number {number} stands for more than one person or appears twice.")
            seen.add(number)
    accounts = set()
    for system, list_name in (("company", "company_accounts.csv"), ("payout", "payout_accounts.csv")):
        for row in tables[list_name]:
            accounts.add((system, row["account"]))
            if row["kind"] == "person" and row["worker_no"] not in names:
                bad(list_name, f"Account {row['account']} belongs to nobody on the HR or contractor list.")
    closed = {}
    for row in sorted(tables["account_history.csv"], key=lambda r: r["at"]):
        key = (row["system"], row["account"])
        if key not in accounts:
            bad("account_history.csv", f"The account history names {row['account']}, which is on no account list.")
        closed[key] = row["event"] == "closed"
    for system, list_name in (("company", "company_accounts.csv"), ("payout", "payout_accounts.csv")):
        for row in tables[list_name]:
            if (row["status"] == "closed") != closed.get((system, row["account"]), False):
                bad(list_name, f"The status of {row['account']} does not match the account history.")


def next_working_day(day, holidays):
    day += timedelta(days=1)
    while day.weekday() > 4 or day in holidays:
        day += timedelta(days=1)
    return day
