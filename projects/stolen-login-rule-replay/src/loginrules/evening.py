"""Turns the record of the evening into the answer for one rule. Every number is counted here from the rows."""

from datetime import date, datetime
from functools import cache
from zoneinfo import ZoneInfo

from . import handover, judge
from .data import load
from .judge import clock, minutes

EASTERN = ZoneInfo("America/New_York")
SYDNEY = ZoneInfo("Australia/Sydney")
RESOURCE = {"Office 365 Exchange Online": "exchange", "Office 365 SharePoint Online": "sharepoint"}
TEST_LIMIT_DAYS = 90
NAMES = {
    "none": "No new rule, as it was",
    "key": "A security key that fake sign-in pages cannot use",
    "risk": "Lock the account when it is flagged high-risk",
    "bind": "Tie the sign-in to the person's own device",
    "seal": "Two locked-away emergency accounts",
}
TRADE = {
    "none": "",
    "key": "phishing-resistant MFA, required by Conditional Access",
    "risk": "risk-based Conditional Access on user risk",
    "bind": "token protection",
    "seal": "break-glass accounts",
}


def eastern(stamp: str) -> str:
    return datetime.fromisoformat(stamp).astimezone(EASTERN).strftime("%H:%M")


def sydney(record_day: str, hhmm: str) -> str:
    return handover.at(record_day, hhmm).astimezone(SYDNEY).strftime("%H:%M")


def as_incident(record: dict) -> dict:
    """The record in the same shape as a practice case, so both are judged by the same code."""
    rows = record["SigninLogs"]
    first, later = rows[0], rows[1:]
    tokens: dict[str, list[str]] = {}
    for row in later:
        if row["ResultType"] == 0:
            tokens.setdefault(RESOURCE[row["ResourceDisplayName"]], []).append(eastern(row["TimeGenerated"]))
    uses = [[eastern(r["TimeGenerated"]), r["Workload"].lower()] for r in record["mailboxAndFileLog"]]
    risk = record["riskDetections"][0]
    return {
        "account": "member",
        # The sign-in went through the false page, and the next use of its session came from another network.
        "by": "thief" if later[0]["IPAddress"] != first["IPAddress"] else "owner",
        "method": "phone_prompt" if "phone" in first["AuthenticationDetails"] else "security_key",
        "client": "browser" if all(r["ClientAppUsed"] == "Browser" for r in rows) else "desktop",
        "device": "registered" if first["DeviceDetail"]["deviceId"] else "unregistered",
        "signin": eastern(first["TimeGenerated"]),
        # When it was detected. RiskLevelAggregated on the 16:52 row was written afterwards and is not used.
        "risk": eastern(risk["detectedDateTime"]),
        "uses": uses,
        "tokens": tokens,
        "end": eastern(next(r for r in rows if r["ResultType"] != 0)["TimeGenerated"]),
    }


@cache
def practice() -> tuple:
    incidents = load("incidents.json")
    return tuple((i, {rule: judge.judge(i, judge.policy(rule)) for rule in judge.RULES}) for i in incidents)


def score(rule: str) -> dict:
    stops = {"prevented", "cut"}
    wrong_stop = wrong_not = 0
    for incident, verdicts in practice():
        for r, v in verdicts.items():
            want = incident["want"][r][0]
            wrong_stop += v["verdict"] in stops and want not in stops
            wrong_not += v["verdict"] == "nothing" and want in stops
    counts = {k: 0 for k in ("prevented", "cut", "nothing", "unknown")}
    listed = []
    for incident, verdicts in practice():
        v = verdicts[rule]
        counts[v["verdict"]] += 1
        listed.append({"title": incident["title"], "verdict": v["verdict"], "why": v["why"],
                       "earliest": v.get("earliest"), "latest": v.get("latest")})
    return {"counts": counts, "list": listed, "said_stop_would_not": wrong_stop, "said_not_would": wrong_not}


def replay(rule: str) -> dict:
    record = load("record.json")
    incident = as_incident(record)
    day, case = record["day"], record["partnerCaseLog"]
    contract = record["contract"]
    first_use = min(minutes(r) for r in incident["tokens"]["exchange"])
    signin, end = minutes(incident["signin"]), minutes(incident["end"])

    if rule == "none":
        verdict = {"verdict": "nothing", "why": "This is what happened."}
    else:
        verdict = judge.judge(incident, judge.policy(rule))
    if verdict["verdict"] == "prevented":
        earliest = latest = signin
    elif verdict["verdict"] == "cut":
        earliest, latest = minutes(verdict["earliest"]), minutes(verdict["latest"])
    else:
        earliest = latest = end
    cuts = verdict.get("cuts", {})

    files = [(eastern(r["TimeGenerated"]), r["Workload"].lower())
             for r in record["mailboxAndFileLog"] if r.get("ClientFile")]

    def opened(which: int) -> int:
        stop = {res: minutes(c[which]) for res, c in cuts.items()}
        default = earliest if which == 0 else latest
        return sum(minutes(t) < stop.get(res, default) for t, res in files)

    marks = [first_use, minutes(case["alert"]), minutes(case["decided_real"]), minutes(case["sessions_ended"]), end]
    labels = [("Nobody knew", "our detection"), ("The partner worked", "outside partner"),
              ("Lay between two desks", None), ("Cutting the access", "our Sydney desk")]
    judged = handover.judge(case["handover"], contract["hand_over_minutes"])
    labels[2] = (labels[2][0], "outside partner" if judged["fault"] == "partner" else "us")
    parts = [
        {"label": label, "owner": owner, "from": clock(a), "to": clock(b), "minutes": b - a,
         "inside": [max(0, min(b, stop) - a) for stop in (earliest, latest)]}
        for (label, owner), a, b in zip(labels, marks, marks[1:])
    ]

    events = [
        ("16:52", "A payroll colleague signs in on a false page and approves the prompt on the phone", "false page"),
        ("17:04", "The same session is used in a browser on another network", "the thief"),
        ("17:09", "A mailbox rule hides replies", "the thief"),
        ("17:20", f"Client files are opened in Word and Excel in the browser, {len(files)} by the end", "the thief"),
        ("17:31", "The identity service raises the person's risk to high, after the sign-in", "identity service"),
        (case["alert"], "Alert reaches the partner", "outside partner"),
        (case["picked_up"], "The partner picks it up", "outside partner"),
        (case["decided_real"], "The partner decides: this is real", "outside partner"),
        (case["handed_over"], "The partner mails the person on duty in the United States, whose duty ended at 18:00", "outside partner"),
        (case["sessions_ended"], "Sydney finds the mail and ends all sessions", "our Sydney desk"),
        (incident["end"], "The last attempt to get in fails", "the thief"),
    ]
    stop_at = signin if verdict["verdict"] == "prevented" else latest
    timeline = [
        {"at": t, "sydney": sydney(day, t) if minutes(t) >= minutes("18:00") else None, "text": text,
         "owner": owner, "after": rule != "none" and verdict["verdict"] != "nothing" and minutes(t) > stop_at}
        for t, text, owner in events
    ]

    clocks = [
        {"name": "Picked up", "limit": contract["pick_up_minutes"],
         "minutes": minutes(case["picked_up"]) - minutes(case["alert"])},
        {"name": "Decided", "limit": contract["decide_minutes"],
         "minutes": minutes(case["decided_real"]) - minutes(case["picked_up"])},
    ]
    for c in clocks:
        c["result"] = "kept" if c["minutes"] <= c["limit"] else "broken"
    clocks.append({"name": "Handed over by phone", "limit": contract["hand_over_minutes"],
                   "minutes": judged["minutes"], "result": judged["result"]})

    inside = [earliest - first_use, latest - first_use]
    inside = [max(0, m) for m in inside]
    files_open = [opened(0), opened(1)] if verdict["verdict"] != "prevented" else [0, 0]
    mail = cuts.get("exchange")
    kept = sum(c["result"] == "kept" for c in clocks)
    partner = (f"The partner kept {kept} of its {len(clocks)} time limits; its call to Sydney was never made, "
               f"and {judged['minutes']} minutes passed.")
    days = (date.fromisoformat(day) - date.fromisoformat(record["emergencyAccountsLastTested"])).days
    return {
        "rule": rule,
        "name": NAMES[rule],
        "trade": TRADE[rule],
        "verdict": verdict["verdict"],
        "why": verdict["why"],
        "answer": [_first_sentence(rule, verdict, inside, len(files), files_open, mail), partner],
        "minutes_inside": inside,
        "files": files_open,
        "ended": [clock(earliest), clock(latest)],
        "mail_closed": mail,
        "cuts": cuts,
        "questions": _questions(rule, incident, verdict),
        "parts": parts,
        "events": timeline,
        "clocks": clocks,
        "fault": judged["fault"],
        "case_log_alone": {"handed_over": case["handed_over"],
                           "minutes": minutes(case["handed_over"]) - minutes(case["decided_real"])},
        "contract_words": contract["words"],
        "list_date": load("duty.json")["current"],
        "emergency_test": {"days_ago": days, "limit": TEST_LIMIT_DAYS},
        "practice": None if rule == "none" else score(rule),
    }


def _first_sentence(rule, verdict, inside, total, files, mail):
    if rule == "none":
        return f"As it was, the thief was inside for {inside[0]} minutes and opened {files[0]} client files."
    if verdict["verdict"] == "prevented":
        return "With this rule the thief never gets in: no session, and no client file opened."
    if verdict["verdict"] == "cut":
        opened = str(files[0]) if files[0] == files[1] else f"{files[0]} to {files[1]}"
        closes = f"mail closes between {mail[0]} and {mail[1]}, " if mail else ""
        return (f"This rule cuts the thief short, it does not keep them out: {closes}files stay open until "
                f"{verdict['latest']}, and {opened} of {total} client files are opened.")
    if rule == "bind":
        return ("This rule would not have stopped it: it ties the sessions of desktop and phone programs, "
                "and this thief used a web browser.")
    if rule == "seal":
        return ("This rule does not act on a stolen login; it is what lets you switch the others on "
                "without locking everybody out.")
    return f"This rule would not have stopped it. {verdict['why']}"


def _questions(rule, incident, verdict):
    if rule == "none":
        return []
    covers = {
        "key": "Yes: every person's sign-in, in a browser or a program.",
        "risk": "Yes: this person, in any program.",
        "bind": "No: it covers desktop and phone programs for mail, files and Teams. The thief used a browser.",
        "seal": "No: it covers only the two emergency accounts. This was a payroll colleague.",
    }[rule]
    acts = {
        "key": f"At the sign-in, {incident['signin']}.",
        "risk": "Inside a running session for mail in the browser; for Word and Excel in the browser only at the next renewal.",
        "bind": "When a program's session is used again.",
        "seal": "Only when an emergency account signs in.",
    }[rule]
    signal = {
        "key": "Yes: the address of the page is checked at the sign-in itself.",
        "risk": f"Not at the sign-in (risk: none). It came at {incident['risk']}.",
        "bind": "Nothing to check: a browser session is not tied here.",
        "seal": "No signal: nothing it watches happened.",
    }[rule]
    return [["Does the rule cover this?", covers], ["At which point does it act?", acts],
            ["Was its signal there yet?", signal]]
