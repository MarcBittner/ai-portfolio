"""Finds the pieces of work in the five record files.

A piece of work is one part of one program that somebody needs. Work that comes once a year is
missing from any short report, so all 24 months are read and the three kinds of record are joined.
What the records cannot settle becomes a question to a role. Nothing is ever called unused.
"""

import calendar

import pandas as pd

THIS_MONTH = (2027, 1)
PASSWORD = "password change"


def month_names(months):
    names = [calendar.month_name[m] for m in months]
    if len(names) == 12:
        return "every month"
    return " and ".join(filter(None, [", ".join(names[:-1]), names[-1]])) if names else ""


def ago(stamp):
    year, month = map(int, stamp.split("-"))
    gap = (THIS_MONTH[0] - year) * 12 + THIS_MONTH[1] - month
    return "last month" if gap == 1 else f"{gap} months ago"


def role(department):
    if department == "Finance":
        return "finance chief"
    return "the registrar" if department == "Registrar" else f"head of {department.lower()}"


def machine_accounts(signins):
    """An account that opens no part of a program and signs in about daily, month after month."""
    daily = signins[(signins["part_used"] == "") & (signins["sign_ins"] >= 28)]
    months = daily.groupby("account")["month"].nunique()
    return sorted(months[months >= 3].index)


def renamed_departments(signins):
    """A name that stops before another starts, used by mostly the same accounts."""
    spans = {d: (g["month"].min(), g["month"].max(), set(g["account"])) for d, g in signins.groupby("department")}
    out = {}
    for old, (_, old_last, old_people) in spans.items():
        for new, (new_first, _, new_people) in spans.items():
            shared = len(old_people & new_people)
            if old_last < new_first and shared * 2 >= len(old_people) and shared * 2 >= len(new_people):
                out[old] = new
    return out


def sign_in_text(rows):
    months = sorted({int(m[5:]) for m in rows["month"]})
    stamps = sorted(set(rows["month"]))
    years = sorted({s[:4] for s in stamps})
    total = int(rows["sign_ins"].sum())
    noun = "sign-in" if total == 1 else "sign-ins"
    if len(months) == 12:
        when = f"used in {len(stamps)} of {len(stamps)} months" if len(stamps) >= 24 else "used in all parts of the year"
    elif len(years) > 1:
        when = f"used every {month_names(months)}"
    else:
        when = f"used in {month_names(months)} {years[0]} only"
    return f"{when}, {total} {noun}, last seen {ago(stamps[-1])}"


def find(records, proof_rows=True):
    """proof_rows=False skips the record tables, which the count over many colleges never shows."""
    signins = records["signins"]
    machines = machine_accounts(signins)
    people_rows = signins[~signins["account"].isin(machines) & (signins["part_used"] != PASSWORD)
                          & (signins["part_used"] != "")]
    renamed = renamed_departments(people_rows)
    people_rows = people_rows.assign(department=people_rows["department"].replace(renamed))
    lists = records["work_lists"].assign(department=records["work_lists"]["department"].replace(renamed))
    files = records["files_sent"]

    used = dict(tuple(people_rows.groupby(["program", "part_used"])))
    listed = {(r["program"], r["work"]): r for r in lists.to_dict("records")}
    sent = dict(tuple(files.groupby(["from_program", "file"])))

    work, questions, ended = [], [], []
    for key in sorted(set(used) | set(listed) | set(sent)):
        program, name = key
        rows, entry, file_rows = used.get(key), listed.get(key), sent.get(key)
        daily = file_rows is not None and file_rows["runs"].mean() >= 20
        if entry and entry["ended"] and (rows is None or rows["month"].max() <= entry["ended"]):
            ended.append({"work": name, "program": program, "department": entry["department"],
                          "ended": entry["ended"]})
            continue
        months = set()
        if rows is not None:
            months = {int(m[5:]) for m in rows["month"]}
        elif file_rows is not None:
            months = {int(m[5:]) for m in file_rows["month"]}
        elif entry:
            months = {int(m) for m in str(entry["months"]).split()}
        if rows is not None:
            department = rows.groupby("department")["sign_ins"].sum().idxmax()
        elif entry:
            department = entry["department"]
        else:
            department = "Finance"

        evidence, proof = [], []
        if rows is not None:
            evidence.append(sign_in_text(rows))
            table = rows.sort_values(["month", "account"], ascending=[False, True])
            proof_rows and proof.append(shown("Sign-ins", table, ["month", "department", "account", "sign_ins"]))
        if file_rows is not None:
            target = file_rows["to_program"].iloc[0]
            when = "every night" if daily else f"each {month_names(sorted({int(m[5:]) for m in file_rows['month']}))}"
            evidence.append(f"a file goes to the {target} {when}")
            table = file_rows.sort_values("month", ascending=False)
            proof_rows and proof.append(shown("Files sent", table, ["last_run", "file", "to_program", "sent_by"]))
        if entry:
            evidence.append(f"on the {entry['department']} list")
            proof_rows and proof.append(shown("Department list", pd.DataFrame([entry]), ["department", "work", "months"]))
        else:
            evidence.append("on no department's list")

        item = {"work": name, "program": program, "department": department, "months": sorted(months),
                "evidence": "; ".join(evidence), "records": proof, "confirm": role(department)}
        if daily:
            item["sure"] = "not sure"
            item["department"] = "no department"
            item["ask"] = item["confirm"] = "finance chief"
            item["question"] = "A machine sends this file every night. Does anyone still need it?"
            questions.append(item)
            continue
        solid = file_rows is not None or (
            rows is not None and (rows["month"].nunique() >= 2 or rows["sign_ins"].sum() >= 4 or bool(entry)))
        if not solid:
            item["sure"] = "not sure"
            item["ask"] = role(department)
            item["question"] = ("The list names it, but no record in two years shows it. Is it still done?"
                                if rows is None else "Opened once and hardly used. Is this a piece of work?")
            questions.append(item)
            continue
        kinds = sum(x is not None for x in (rows, file_rows, entry))
        both_years = rows is not None and len(rows) > rows.assign(m=rows["month"].str[5:])[["m", "account"]] \
            .drop_duplicates().shape[0]
        item["sure"] = "sure" if kinds >= 2 or both_years else "fairly sure"
        work.append(item)

    people = {p: sorted(set(g["account"])) for p, g in people_rows.groupby("program")}
    return {"work": work, "questions": questions, "ended": ended, "renamed": renamed, "machines": machines,
            "people": people}


def cell(column, value):
    text = str(value)
    if column == "months":
        return month_names([int(m) for m in text.split()])
    if column in ("month", "ended") and text:
        return f"{calendar.month_name[int(text[5:])]} {text[:4]}"
    if column == "last_run" and text:
        year, month, day = map(int, text.split("-"))
        return f"{calendar.month_name[month]} {day}, {year}"
    return text.replace("_", " ")


def shown(title, table, columns, limit=6):
    rows = [[cell(c, v) for c, v in zip(columns, row)] for row in table[columns].head(limit).values.tolist()]
    names = [c.replace("sign_ins", "sign-ins").replace("_", " ") for c in columns]
    return {"title": title, "columns": names, "rows": rows,
            "more": max(0, len(table) - limit)}
