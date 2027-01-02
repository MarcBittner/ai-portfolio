"""The working paper: enough for a second auditor to repeat the test and get the same."""

import csv
import hashlib
import io
import zipfile

from replytest import engine, records

HEAD = ["worker_no", "name", "list", "list_line", "last_day", "deadline", "system", "account", "account_file",
        "account_line", "closed_at", "result"]


def _csv(rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerows(rows)
    return out.getvalue()


def leaver_rows(files):
    tables, _ = records.load(files)
    gone = engine.leavers(tables)
    late = {(a["system"], a["account"]) for a in engine.exposures(tables, gone)}
    closed = {}
    for row in sorted(tables["account_history.csv"], key=lambda r: r["at"]):
        key = (row["system"], row["account"])
        closed[key] = row["at"].isoformat(sep=" ") if row["event"] == "closed" else ""
    accounts = {}
    for system, name in (("company", "company_accounts.csv"), ("payout", "payout_accounts.csv")):
        for row in tables[name]:
            accounts.setdefault(row["worker_no"], []).append((system, name, row))
    rows = [HEAD]
    for person in gone:
        start = [person["worker_no"], person["name"], person["list"], person["line"], person["last_day"],
                 person["deadline"]]
        mine = accounts.get(person["worker_no"], [])
        if not mine:
            rows.append(start + ["", "", "", "", "", "no account on either system"])
        for system, name, row in mine:
            key = (system, row["account"])
            rows.append(start + [system, row["account"], name, row["_line"], closed.get(key, ""),
                                 "outlived the rule" if key in late else "ended in time"])
    return rows


def build(files, result, page):
    names = sorted(n for n in files if n != "accounts_today.csv" or result["reply"] == "C")
    sources = [["file", "sha256", "rows"]]
    for name in names:
        text = files[name]
        sources.append([name, hashlib.sha256(text.encode()).hexdigest(), max(len(records.parse(text)) - 1, 0)])
    text = [f"Reply tested: {result['claim']}", f"Decision: {result['decision']}", ""]
    for title, key in (("What should happen", "should"), ("What we found", "found"), ("Why it happened", "why"),
                       ("What it could cost", "cost"), ("What the records say", "records")):
        text += [title] + [f"  {line}" for line in page[key]] + [""]
    text += [f"How serious: {page['rating']}. {page['fact']}", "", "Who fixes it and by when"]
    text += [f"  {o['who']}, by {o['by']}: {o['what']}" for o in page["owners"]] + ["", page["scope"]]
    parts = {"result.txt": "\n".join(text) + "\n", "leavers.csv": _csv(leaver_rows(files)),
             "sources.csv": _csv(sources), "rating_table.json": (engine.DATA / "rating_table.json").read_text()}
    parts.update({f"sources/{name}": files[name] for name in names})
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, body in parts.items():
            # A fixed time stamp, so the same records give the same file.
            info = zipfile.ZipInfo(name, date_time=(2027, 1, 4, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, body)
    return out.getvalue()
