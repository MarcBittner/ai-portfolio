"""The rule, who still had access, what that access could do together, and the test of each reply."""

import json
from datetime import date, datetime, time, timedelta
from pathlib import Path

from replytest import records
from replytest.records import PERIOD_FROM, PERIOD_TO, TODAY

DATA = Path(__file__).parent / "data"
TABLE = json.loads((DATA / "rating_table.json").read_text())
LINE = TABLE["money_line_usd"]
END = datetime.combine(TODAY + timedelta(days=1), time())

REPLIES = {
    "A": "Neither account was used after the last day.",
    "B": "No large payout leaves without a manager's approval.",
    "C": "We closed both accounts this morning.",
}
CAUSES = {
    "contractor": "Contractors are not on the HR list that starts the closing.",
    "late": "The last day was entered late, so the daily run had already passed it.",
    "unknown": "The records do not say why the closing did not reach this account.",
}
OWNERS = {
    "contractor": ("Head of vendor management", ("Put every contractor on the list that starts the closing, "
                   "and close passwords the payout system holds itself."), {"High": 45, "Medium": 75, "Low": 105}),
    "late": ("Head of HR operations", ("Make the closing run pick up a last day that is entered late, "
             "and report each late entry."), {"High": 30, "Medium": 60, "Low": 90}),
    "unknown": ("Head of IT operations", "Find out why the closing did not reach the account, then fix that step.",
                {"High": 30, "Medium": 60, "Low": 90}),
}


def sample():
    return {path.name: path.read_text() for path in sorted((DATA / "records").glob("*.csv"))}


def nice(day):
    return f"{day:%B} {day.day}, {day.year}"


def short(day):
    return f"{day:%B} {day.day}"


def money(amount):
    return f"{amount:,} dollars"


def _open_spans(system, row, history):
    start = datetime.combine(row["created"] or PERIOD_FROM, time())
    spans = []
    for event in history.get((system, row["account"]), []):
        if event["event"] == "closed" and start is not None:
            spans.append((start, event["at"]))
            start = None
        elif event["event"] == "reopened" and start is None:
            start = event["at"]
    if start is not None:
        spans.append((start, END))
    return spans


def _overlap(first, second):
    out = []
    for a, b in first:
        for c, d in second:
            if max(a, c) < min(b, d):
                out.append((max(a, c), min(b, d)))
    return out


def _after(spans, moment):
    return [(max(a, moment), b) for a, b in spans if b > moment]


def leavers(tables):
    people = {}
    for list_name in ("hr_employees.csv", "contractors.csv"):
        for row in tables[list_name]:
            people.setdefault(row["worker_no"], []).append((list_name, row))
    out = []
    holidays = {row["date"] for row in tables["holidays.csv"]}
    for number, entries in people.items():
        for list_name, row in entries:
            last = row["last_day"]
            if not last or not PERIOD_FROM <= last <= PERIOD_TO:
                continue
            due = records.next_working_day(last, holidays)
            # The same worker number going on, on either list, is a change of role and not a departure.
            stayed = any(
                other is not row and other["start_date"] and other["start_date"] <= due
                and (not other["last_day"] or other["last_day"] > last)
                for _, other in entries
            )
            if not stayed:
                out.append({"worker_no": number, "name": row["name"], "team": row["team"], "list": list_name,
                            "line": row["_line"], "last_day": last, "entered": row["last_day_entered_on"],
                            "deadline": due})
    return sorted(out, key=lambda p: (p["last_day"], p["worker_no"]))


def join_counts(tables):
    lists = {
        "HR list": {r["worker_no"] for r in tables["hr_employees.csv"]},
        "contractor list": {r["worker_no"] for r in tables["contractors.csv"]},
        "company sign-in": {r["worker_no"] for r in tables["company_accounts.csv"] if r["kind"] == "person"},
    }
    everyone = set().union(*lists.values())
    only = {label: sum(1 for n in numbers if sum(n in other for other in lists.values()) == 1)
            for label, numbers in lists.items()}
    return {"on_list": {k: len(v) for k, v in lists.items()}, "workers": len(everyone), "only_on_one": only,
            "service_accounts": sum(1 for r in tables["company_accounts.csv"] if r["kind"] != "person")}


def exposures(tables, gone):
    """Accounts of leavers that were still usable after the end of the next working day."""
    history = {}
    for row in sorted(tables["account_history.csv"], key=lambda r: r["at"]):
        history.setdefault((row["system"], row["account"]), []).append(row)
    company, payout = {}, {}
    for row in tables["company_accounts.csv"]:
        company.setdefault(row["worker_no"], []).append(row)
    for row in tables["payout_accounts.csv"]:
        if row["kind"] == "person":
            payout.setdefault(row["worker_no"], []).append(row)
    found = []
    for person in gone:
        cutoff = datetime.combine(person["deadline"] + timedelta(days=1), time())
        doors = company.get(person["worker_no"], [])
        door_spans = [span for row in doors for span in _open_spans("company", row, history)]
        used_doors = set()
        for row in payout.get(person["worker_no"], []):
            spans = _open_spans("payout", row, history)
            if row["sign_in"] == "company":
                spans = _overlap(spans, door_spans)
            spans = _after(spans, cutoff)
            if spans:
                if row["sign_in"] == "company":
                    used_doors.update(d["account"] for d in doors)
                found.append({"person": person, "account": row["account"], "system": "payout", "row": row,
                              "spans": spans, "sign_in": row["sign_in"], "enter": row["can_enter"] == "yes",
                              "release": row["can_release_own"] == "yes", "approve": row["can_approve"] == "yes",
                              "read": row["can_read_customers"] == "yes", "cap": row["daily_cap_usd"] or 0})
        for row in doors:
            spans = _after(_open_spans("company", row, history), cutoff)
            if spans and row["account"] not in used_doors:
                found.append({"person": person, "account": row["account"], "system": "company", "row": row,
                              "spans": spans, "sign_in": "company", "enter": False, "release": False,
                              "approve": False, "read": False, "cap": 0})
    return found


def reach(open_accounts, ceiling):
    """Most the open accounts could send in one day with no present employee stopping it, by account."""
    out = {}
    for account in open_accounts:
        amount = 0
        if account["enter"]:
            # Another leaver's account, or the same leaver's second one, satisfies the system's approval.
            if any(o["approve"] and o["account"] != account["account"] for o in open_accounts):
                amount = account["cap"]
            elif account["release"]:
                amount = account["cap"] if ceiling is None else min(account["cap"], ceiling)
        out[account["account"]] = amount
    return out


def worst_day(found, ceiling):
    best, at_day, shares = 0, None, {}
    day = PERIOD_FROM
    while day <= TODAY:
        start, end = datetime.combine(day, time()), datetime.combine(day + timedelta(days=1), time())
        live = [a for a in found if any(s < end and e > start for s, e in a["spans"])]
        amounts = reach(live, ceiling)
        if sum(amounts.values()) > best:
            best, at_day, shares = sum(amounts.values()), day, amounts
        day += timedelta(days=1)
    return best, at_day, shares


def rate(found, best):
    if not found:
        return "No finding"
    if best >= LINE:
        return "High"
    if best > 0 or any(a["enter"] or a["approve"] or a["read"] for a in found):
        return "Medium"
    return "Low"


def test_approval(tables, problems):
    """The second control: switched on every day, and every large payout properly approved."""
    reasons = [p["text"] for p in problems if p["role"] == "control"]
    settings = sorted((r for r in tables["approval_setting.csv"]), key=lambda r: r["from_date"])
    days_off, uncovered = [], 0
    day = PERIOD_FROM
    while day <= TODAY:
        now = next((r for r in settings if r["from_date"] <= day and (not r["to_date"] or day <= r["to_date"])), None)
        if now is None:
            uncovered += 1
        elif now["switched"] != "on":
            days_off.append(day)
        day += timedelta(days=1)
    if days_off:
        reasons.append(f"The setting was off on {len(days_off)} days, from {short(days_off[0])} "
                       f"to {short(days_off[-1])}.")
    if uncovered:
        reasons.append(f"The history of the setting does not cover {uncovered} days.")
    on = [r for r in settings if r["switched"] == "on"]
    limit = max((r["limit_usd"] for r in on if r["limit_usd"] != ""), default=0)
    counted = "each_payout" if any(r["counted"] != "day_total" for r in on) else "day_total"

    owner = {r["account"]: r["worker_no"] for r in tables["payout_accounts.csv"]}
    managers = {}
    for row in tables["approvers.csv"]:
        managers.setdefault(row["worker_no"], []).append((row["from_date"], row["to_date"]))
    left = {}
    for list_name in ("hr_employees.csv", "contractors.csv"):
        for row in tables[list_name]:
            left.setdefault(row["worker_no"], []).append((row["start_date"] or date.min, row["last_day"] or date.max))

    months = {m: {"payouts": 0, "large": 0, "approved": 0} for m in range(7, 13)}
    totals, faults = {}, {}
    for row in sorted(tables["payouts.csv"], key=lambda r: r["entered_at"]):
        when = row["entered_at"].date()
        if not PERIOD_FROM <= when <= PERIOD_TO:
            continue
        key = (row["entered_by"], when)
        totals[key] = totals.get(key, 0) + row["amount_usd"]
        month = months[when.month]
        month["payouts"] += 1
        if (totals[key] if counted == "day_total" else row["amount_usd"]) <= limit:
            continue
        month["large"] += 1
        approver = owner.get(row["approved_by"])
        signed = (row["sent_at"] or row["entered_at"]).date()
        if not row["approved_by"]:
            fault = "had no approver"
        elif approver is None:
            fault = "was approved by an account that is on no list"
        elif approver == owner.get(row["entered_by"]):
            fault = "was approved by the sender's own second account"
        elif not any(a <= when and (not b or when <= b) for a, b in managers.get(approver, [])):
            fault = "was approved by somebody who was not on the list of managers that day"
        elif not any(a <= signed <= b for a, b in left.get(approver, [])):
            fault = "was approved by somebody who was no longer employed that day"
        else:
            month["approved"] += 1
            continue
        faults.setdefault(fault, []).append(row["id"])
    for fault, ids in faults.items():
        if len(ids) > 1:
            fault = fault.replace("was ", "were ", 1)
        reasons.append(f"{len(ids)} large payout{'s' if len(ids) > 1 else ''} {fault} (first: {ids[0]}).")
    table = [{"month": date(2026, m, 1).strftime("%B"), **v,
              "days_off": sum(1 for d in days_off if d.month == m and d.year == 2026)} for m, v in months.items()]
    return {"holds": not reasons, "reasons": reasons, "limit": limit, "counted": counted, "months": table,
            "large": sum(v["large"] for v in months.values()),
            "approved": sum(v["approved"] for v in months.values())}


def test_use(tables, problems, accounts):
    """Did anybody use a leaver's open accounts after the last day, and can the logs show it?"""
    last = accounts[0]["person"]["last_day"]
    manifest = {r["file"]: r for r in tables["exports.csv"]}
    mine = {a["account"] for a in accounts}
    mine |= {r["account"] for r in tables["company_accounts.csv"]
             if r["worker_no"] == accounts[0]["person"]["worker_no"]}
    mail, used, reaches, broken = 0, [], [], []
    for name in sorted({"signin_company.csv" if a["sign_in"] == "company" else "signin_payout.csv"
                        for a in accounts}):
        rows = tables[name]
        stated = manifest.get(name, {}).get("covers_from")
        first = min((r["at"].date() for r in rows), default=None)
        start = max(stated, first) if stated and first else None
        reaches.append({"log": records.LABEL[name], "from": start, "reaches": bool(start and start <= last + timedelta(days=1))})
        broken += [p["text"] for p in problems if p["file"] == name]
    for name in ("signin_company.csv", "signin_payout.csv"):
        for row in tables[name]:
            if row["account"] in mine and row["at"].date() > last:
                if row["client"] == "mail program":
                    mail += 1
                else:
                    used.append(row["at"])
    entered = [r["id"] for r in tables["payouts.csv"] if r["entered_by"] in mine and r["entered_at"].date() > last]
    days = (TODAY - last).days
    note = (f" {mail} sign-ins came from a mail program checking mail. That is not a person signing in." if mail
            else "")
    ledger = (f" {len(entered)} payouts were entered under these accounts after the last day." if entered
              else " The payout records show no payout entered under these accounts after the last day.")
    if used or entered:
        when = f"a person signed in {len(used)} times, first on {short(min(used))}" if used else "payouts were entered"
        state, text = "used", f"Not true: after the last day {when}."
    elif broken or not all(r["reaches"] for r in reaches):
        state = "cannot"
        short_log = next((r for r in reaches if not r["reaches"]), reaches[0])
        from_text = f"starts {short(short_log['from'])}" if short_log["from"] else "is unusable"
        text = (f"Cannot be proven: {short_log['log']} {from_text}, and it is {days} days since the last day."
                + ledger + note)
    else:
        state = "proven"
        starts = short(reaches[0]["from"])
        text = (f"Proven: {reaches[0]['log']} reaches back to {starts}, past the last day, and shows no sign-in "
                f"by a person." + note)
    return {"state": state, "text": text, "days": days, "reaches": reaches, "mail": mail,
            "payouts_after": len(entered)}


def _cause(person, tables):
    ran = any(r["worker_no"] == person["worker_no"] for r in tables["closing_runs.csv"])
    entered, last = person["entered"], person["last_day"]
    if not ran and person["list"] == "contractors.csv":
        return "contractor", "The closing run has no entry for this worker number."
    if entered and entered > last:
        return "late", (f"{short(last)} was typed in on {short(entered)}, {(entered - last).days} days later. "
                        "The closing run has no entry.")
    return "unknown", "The closing run has an entry." if ran else "The closing run has no entry."


def _closed_today(tables, problems, accounts):
    rows = {(r["system"], r["account"]): r for r in tables["accounts_today.csv"]}
    wrong = [p for p in problems if p["role"] == "today"]
    still = []
    for account in accounts:
        if account["spans"][-1][1] < END:
            continue
        row = rows.get((account["system"], account["account"]))
        if not row or row["status"] != "closed":
            still.append(account["account"])
    if wrong:
        return {"state": "cannot", "text": "Cannot be checked: " + wrong[0]["text"]}
    if still:
        return {"state": "false", "text": f"Not true: {', '.join(still)} is still open on today's list."}
    times = [rows[key]["closed_at"] for a in accounts
             if (key := (a["system"], a["account"])) in rows and rows[key]["closed_at"]]
    when = f", closed {short(max(times))} at {max(times):%H:%M}" if times else " (closed earlier)"
    return {"state": "true", "text": f"True: closed on today's account list{when}."}


def _payouts_after(tables, found):
    last = {}
    for account in found:
        last[account["account"]] = account["person"]["last_day"]
    return sum(1 for r in tables["payouts.csv"]
               if r["entered_by"] in last and r["entered_at"].date() > last[r["entered_by"]])


def _exposed_days(found):
    days = set()
    for account in found:
        for start, end in account["spans"]:
            day = start.date()
            while day <= TODAY and datetime.combine(day, time()) < end:
                days.add(day)
                day += timedelta(days=1)
    return len(days)


def run(files, reply):
    if reply not in REPLIES:
        raise ValueError("reply must be A, B or C")
    tables, problems = records.load(files)
    gone = leavers(tables)
    found = exposures(tables, gone)
    control = test_approval(tables, problems) if reply == "B" else None
    ceiling = control["limit"] if control and control["holds"] and control["counted"] == "day_total" else None
    plain, plain_day, plain_shares = worst_day(found, None)
    best, best_day, shares = worst_day(found, ceiling)

    shared = []
    for row in tables["payout_accounts.csv"]:
        if row["kind"] != "shared" or row["status"] != "open":
            continue
        for person in gone:
            changed = row["password_changed_on"]
            if person["worker_no"] in row["known_to"].split(";") and (not changed or changed <= person["last_day"]):
                shared.append(f"{person['name']} knew the password of the shared account {row['account']}, "
                              "and it has not been changed since they left.")

    blocking = [p["text"] for p in problems if p["role"] == "people"]
    rating, rating_without = rate(found, best), rate(found, plain)
    if rating != "High" and (blocking or shared):
        rating = "Cannot say"
    if rating_without != "High" and (blocking or shared):
        rating_without = "Cannot say"

    people = []
    by_worker = {}
    for account in found:
        by_worker.setdefault(account["person"]["worker_no"], []).append(account)
    for accounts in by_worker.values():
        person = accounts[0]["person"]
        cause, evidence = _cause(person, tables)
        spans = [s for a in accounts for s in a["spans"]]
        entry = {
            "name": person["name"], "team": person["team"], "worker_no": person["worker_no"],
            "contractor": person["list"] == "contractors.csv", "last_day": nice(person["last_day"]),
            "deadline": nice(person["deadline"]),
            "open_until": None if max(s[1] for s in spans) == END else nice(max(s[1] for s in spans).date()),
            "own_password": any(a["sign_in"] == "own_password" for a in accounts),
            "sends": any(a["enter"] and a["release"] for a in accounts),
            "enters": any(a["enter"] for a in accounts), "approves": any(a["approve"] for a in accounts),
            "reads": any(a["read"] for a in accounts),
            "alone_usd": sum(plain_shares.get(a["account"], 0) for a in accounts),
            "alone_now_usd": sum(shares.get(a["account"], 0) for a in accounts),
            "cause": cause, "cause_evidence": evidence,
        }
        if reply == "A":
            entry["use"] = test_use(tables, problems, accounts)
        if reply == "C":
            entry["closed_today"] = _closed_today(tables, problems, accounts)
        people.append(entry)

    sending = [p for p in people if p["alone_usd"]]
    result = {
        "reply": reply, "claim": REPLIES[reply], "rating": rating, "rating_without": rating_without,
        "finding_open": rating != "No finding", "could_send_usd": best, "could_send_before_usd": plain,
        "worst_day": nice(best_day or plain_day) if (best_day or plain_day) else None,
        "alone_before_usd": max((p["alone_usd"] for p in sending), default=0),
        "alone_after_usd": max((p["alone_now_usd"] for p in sending), default=0),
        "people": people, "shared": shared, "for_a_person": bool(shared), "problems": [p["text"] for p in problems],
        "blocking": blocking, "control": control, "leavers": len(gone),
        "employees": sum(p["list"] == "hr_employees.csv" for p in gone),
        "contractors": sum(p["list"] == "contractors.csv" for p in gone),
        "lists": join_counts(tables), "payouts_after": _payouts_after(tables, found),
        "exposed_days": _exposed_days(found),
    }
    result["decision"] = decision(result)
    return result


def decision(result):
    rating, people, reply = result["rating"], result["people"], result["reply"]
    if rating == "Cannot say":
        why = (result["blocking"] or result["shared"])[0]
        return f"Cannot say. {why} A person has to settle this before a rating goes to the committee."
    if rating == "No finding":
        return "No finding. Every leaver's access ended by the end of the next working day."
    unchanged = f"{rating}, unchanged"
    if reply == "A":
        states = [p["use"]["state"] for p in people]
        if "used" in states:
            return f"{unchanged}. The reply is not true: an account was used after the last day."
        if all(s == "proven" for s in states):
            return f"{unchanged}. No use is proven, but the rating is about what the access could do."
        proven = " and ".join(p["name"] for p in people if p["use"]["state"] == "proven") or "nobody"
        open_ = " and ".join(p["name"] for p in people if p["use"]["state"] == "cannot")
        return (f"{unchanged}. 'Not used' is proven for {proven} and cannot be proven for {open_}. "
                "Either way the rating is about what the access could do.")
    if reply == "B":
        control = result["control"]
        if not control["holds"]:
            return f"{unchanged}. The approval step does not count. {control['reasons'][0]}"
        if rating != result["rating_without"]:
            return (f"{rating}, down from {result['rating_without']}. The approval step held all half year. "
                    f"The finding stays open.")
        return f"{unchanged}. The approval step ran, but it does not cut enough of what these accounts could send."
    false = [p["name"] for p in people if p["closed_today"]["state"] != "true"]
    if false:
        return f"{unchanged}, and still open. The reply is not shown to be true for {' or '.join(false)}."
    return (f"{unchanged}, and the finding stays open. Closed today. Not yet proven fixed: "
            "test again after the next 20 people have left.")
