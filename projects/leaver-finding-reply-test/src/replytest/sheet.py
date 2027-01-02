"""The one page for the audit committee, written from the figures of the run."""

from datetime import timedelta

from replytest import engine, records
from replytest.engine import LINE, money, nice, short
from replytest.records import TODAY


def _both(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _accounts(count):
    return "this account" if count == 1 else "these accounts together"


def _found(person):
    who = f"{person['name']} ({person['team'].lower()}, {'contractor' if person['contractor'] else 'employee'}, " \
          f"last day {person['last_day']}): "
    can = []
    if person["sends"]:
        can.append("send payouts")
    elif person["enters"]:
        can.append("enter payouts")
    if person["approves"]:
        can.append("approve payouts")
    if person["reads"]:
        can.append("read customer records")
    can = _both(can) if can else "open pages that show nothing private"
    until = f"until {person['open_until']}" if person["open_until"] else "on December 31"
    if person["own_password"]:
        how = f"the payout system has its own password for this account, and it still worked {until}."
    else:
        how = f"the company sign-in, which opens the payout system, was still open {until}."
        if not (person["sends"] or person["enters"] or person["approves"] or person["reads"]):
            how = f"the company sign-in was still open {until}."
    return f"{who}{how} The account could {can}."


def _due(days, holidays):
    return nice(records.next_working_day(TODAY + timedelta(days=days - 1), holidays))


def _owners(result, holidays):
    rating = result["rating"] if result["rating"] in ("High", "Medium", "Low") else "High"
    out = []
    for cause in dict.fromkeys(p["cause"] for p in result["people"]):
        role, action, days = engine.OWNERS[cause]
        out.append({"who": role, "what": action, "by": _due(days[rating], holidays)})
    if result["rating"] == "Cannot say":
        out.insert(0, {"who": "Audit director", "what": "Settle what is missing before this page goes out.",
                       "by": _due(5, holidays)})
    return out


def _deciding_fact(result):
    rating, total = result["rating"], result["could_send_usd"]
    count = sum(1 for p in result["people"] if p["alone_now_usd"])
    if rating == "Cannot say":
        return (result["blocking"] or result["shared"])[0]
    if rating == "No finding":
        return "No access outlived the end of the next working day."
    if rating == "Low":
        return "The access changes nothing and shows nothing private."
    if rating == "High":
        return (f"{_accounts(count).capitalize()} could send {money(total)} in one day with no present employee "
                f"stopping it. High starts at {money(LINE)}.")
    if not total:
        return "The access can change or read something that matters, but cannot send money on its own."
    return (f"Without a manager's yes, {_accounts(count)} could send {money(total)} in one day. "
            f"That is below the {money(LINE)} where High starts. It is not nothing, so it stays Medium.")


def _records_say(result):
    lines = []
    control = result["control"]
    if result["reply"] == "B":
        if control["holds"]:
            lines.append(f"The approval step held: {control['approved']} of {control['large']} large payouts from "
                         "July to December had a proper approver, and the setting was on every day. Large means it "
                         f"takes the sender's total for the day above {money(control['limit'])}.")
        else:
            lines.append("The approval step does not count. " + " ".join(control["reasons"]))
    for person in result["people"]:
        if result["reply"] == "A":
            text = person["use"]["text"]
        elif result["reply"] == "C":
            text = person["closed_today"]["text"]
        elif person["alone_usd"] != person["alone_now_usd"]:
            text = (f"The account alone could send {money(person['alone_usd'])} a day without the approval step, "
                    f"and {money(person['alone_now_usd'])} with it.")
        else:
            text = f"The approval step changes nothing: {money(person['alone_now_usd'])} a day."
        lines.append(f"{person['name']}: {text}")
    if result["reply"] != "B" and result["people"]:
        lines.append("This reply claims no second protection, so none was counted.")
    return lines


def _not_tested(result):
    gaps = ["systems other than the company sign-in and the payout system",
            "anybody who is on none of the three lists"]
    if result["reply"] == "A":
        for person in result["people"]:
            if person["use"]["state"] == "cannot":
                reach = person["use"]["reaches"][0]
                if reach["from"]:
                    gaps.insert(0, f"sign-ins before {short(reach['from'])} in {reach['log']}")
    return gaps


def build(result, holidays):
    people = result["people"]
    total = result["leavers"]
    late = len(people)
    rule = engine.TABLE["rule"]
    found = [(f"{total} people left from July 1 to December 31, 2026. For {total - late} all access ended in time. "
              f"For {late} it did not.")] + [_found(p) for p in people]
    if not people:
        found = [f"{total} people left from July 1 to December 31, 2026. No access was found that outlived the rule."]
    if result["reply"] == "C" and people:
        found.append("The payments team closed the accounts this morning. The finding is about the days before that.")
    sent = (f"Up to {money(result['could_send_usd'])} could have been sent in a single day with no present employee "
            "stopping it.")
    cost = [sent if result["could_send_usd"] else "No money could be sent by this access alone."]
    if people:
        after = result["payouts_after"]
        cost.append(f"{after or 'No'} payout{'s were' if after > 1 else ' was'} entered under these accounts after "
                    "the last day.")
    shared = result["shared"]
    why = [f"{p['name']}: {engine.CAUSES[p['cause']]} {p['cause_evidence']}" for p in people]
    return {
        "should": [rule] + [f"{p['name']}: by the end of {p['deadline']}." for p in people],
        "found": found + shared,
        "why_note": "Probable, until the owner agrees.",
        "why": why or ["Nothing to explain."],
        "cost": cost,
        "rating": result["rating"],
        "fact": _deciding_fact(result),
        "says": result["claim"],
        "records": _records_say(result),
        "owners": _owners(result, holidays) if people or result["rating"] == "Cannot say" else [],
        "scope": (f"Scope: {total} leavers ({result['employees']} employees, {result['contractors']} contractors), "
                  "company sign-in and payout system, July 1 to December 31, 2026. Not tested: "
                  f"{'; '.join(_not_tested(result))}."),
    }
