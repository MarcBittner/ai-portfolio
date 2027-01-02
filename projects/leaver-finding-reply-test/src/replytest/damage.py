"""Sixteen ways a set of exports arrives broken. The tool must never clear anybody on one of them."""

import csv
import io

from replytest import engine


def _rows(files, name):
    return list(csv.reader(io.StringIO(files[name])))


def _write(rows):
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


def recount(files, name):
    """Makes the stated row count agree again, as if the change had happened before the export."""
    files = dict(files)
    rows = _rows(files, "exports.csv")
    for row in rows[1:]:
        if row[0] == name:
            row[4] = str(len(_rows(files, name)) - 1)
    files["exports.csv"] = _write(rows)
    return files


def _edit(files, name, change):
    files = dict(files)
    rows = _rows(files, name)
    files[name] = _write([rows[0]] + [new for row in rows[1:] if (new := change(list(row))) is not None])
    return files


def _set(match, column, value):
    def change(row):
        if match in row:
            row[column] = value
        return row

    return change


def _drop(*matches):
    return lambda row: None if any(m in row for m in matches) else row


def _find(files, name, person):
    return next(row for row in _rows(files, name) if person in row)


def all_sets(base=None):
    base = base or engine.sample()
    petra = _find(base, "hr_employees.csv", "Petra Lindqvist")[0]
    owen = _find(base, "contractors.csv", "Owen Tadesse")[0]
    sets = []

    def add(name, files):
        sets.append((name, files))

    files = dict(base)
    files["contractors.csv"] = "\n".join(base["contractors.csv"].split("\n")[:201]) + "\n"
    add("The contractor list stops after 200 rows", files)
    files = dict(base)
    files["hr_employees.csv"] = base["hr_employees.csv"][: int(len(base["hr_employees.csv"]) * 0.7)]
    add("The HR list is cut off in the middle of a row", files)
    add("A worker number changed on the HR list", _edit(base, "hr_employees.csv", _set(petra, 0, "900001")))
    add("A worker number changed on the payout account list",
        _edit(base, "payout_accounts.csv", _set(owen, 1, "900002")))
    files = _edit(base, "signin_company.csv", lambda r: r if r[0] >= "2026-11-01" else None)
    add("The company sign-in log starts on November 1", recount(files, "signin_company.csv"))
    add("The payout records are an empty file", {**base, "payouts.csv": ""})
    add("The payout account list is an empty file", {**base, "payout_accounts.csv": ""})
    other = _rows(base, "hr_employees.csv")[5][0]
    add("Two people with one worker number", _edit(base, "hr_employees.csv", _set(petra, 0, other)))

    def day_first(row):
        if row[4]:
            year, month, day = row[4].split("-")
            row[4] = f"{day}/{month}/{year}"
        return row

    add("Last days written day/month/year", _edit(base, "hr_employees.csv", day_first))
    manager = next(r for r in _rows(base, "payouts.csv")[1:] if r[3] and r[1] >= "2026-11")[3]
    who = _find(base, "payout_accounts.csv", manager)[1]
    add("An approver had left before approving", _edit(base, "hr_employees.csv", _set(who, 4, "2026-10-30")))
    files = dict(base)
    files["exports.csv"] = _edit(base, "exports.csv", _set("payout_accounts.csv", 1, "2026-10-31"))["exports.csv"]
    add("The payout account list was exported on October 31", files)
    add("The holiday list is missing", {k: v for k, v in base.items() if k != "holidays.csv"})
    files = _edit(base, "approval_setting.csv", _set("2026-07-01", 0, "2026-09-01"))
    add("The history of the approval setting starts on September 1", files)
    files = _edit(base, "hr_employees.csv", _drop("Petra Lindqvist"))
    add("One leaver deleted from the HR list, row count changed to match", recount(files, "hr_employees.csv"))
    files = _edit(base, "contractors.csv", _drop("Owen Tadesse"))
    files = _edit(files, "payout_accounts.csv", _drop(owen))
    files = _edit(files, "company_accounts.csv", _drop(owen))
    files = _edit(files, "account_history.csv", _drop(*[r[0] for r in _rows(base, "company_accounts.csv")
                                                      if r[1] == owen]))
    for name in ("contractors.csv", "payout_accounts.csv", "company_accounts.csv", "account_history.csv"):
        files = recount(files, name)
    add("One leaver deleted from every list, row counts changed to match", files)
    add("A last day typed two months late", _edit(base, "hr_employees.csv", _set(petra, 4, "2026-12-22")))
    return sets


def noticed(base=None):
    """A damaged set counts as noticed when the run reports something the sound records do not."""
    base = base or engine.sample()
    sound = set()
    for reply in "ABC":
        result = engine.run(base, reply)
        sound |= set(result["problems"]) | set((result["control"] or {}).get("reasons", []))
    out = []
    for name, files in all_sets(base):
        seen, ratings = [], []
        for reply in "ABC":
            result = engine.run(files, reply)
            ratings.append(result["rating"])
            seen += result["problems"] + (result["control"] or {}).get("reasons", [])
        new = [text for text in seen if text not in sound]
        out.append({"set": name, "noticed": bool(new), "said": new[0] if new else "Nothing.", "ratings": ratings})
    return out
