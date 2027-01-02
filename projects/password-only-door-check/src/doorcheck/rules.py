"""One check of Monday: two answers per account, the rows that need work, and the approval."""
import copy
import hashlib
import json
from datetime import date, timedelta

from . import engine
from .costs import ASSUMED, BEFORE, CAUSES, DAY_30, DAY_90, HOUR_DOLLARS, KEY_DOLLARS

CHOICES = ("everyone", "site", "ready")
LATER_WHEN_READY = ("claimable", "unused", "program", "shared", "blocked_method")
CHOICE_NAMES = {
    "everyone": "Everyone on Monday",
    "site": "Everyone on Monday, set-up only at a company site or with a one-time pass",
    "ready": "Those who are ready on Monday, the others within 30 days",
}
MONDAY = date(2027, 1, 11)
MONDAY_RULE = "Second step for all staff"
SETUP_RULE = "Set up a second step only at company sites or with a one-time pass"
REPORT_ONLY = "enabledForReportingButNotEnforced"
REPORT_ONLY_NOTE = ("Report-only tells you nothing about this rule: Microsoft's test mode does not evaluate rules "
                    "on user actions. Try it on a small group, switched on.")


class Refused(Exception):
    pass


def fingerprint(exports: dict, choice: str) -> str:
    body = json.dumps([choice, exports], sort_keys=True).encode()
    return hashlib.sha256(body).hexdigest()[:16]


def _monday_rule(exports):
    return next(p for p in exports["policies"]["value"] if p["displayName"] == MONDAY_RULE)


def _ready_ids(company):
    return sorted(i for i, r in company.registration.items() if r.get("isMfaCapable"))


def _setup_rule(company):
    return {"displayName": SETUP_RULE, "state": "enabled",
            "conditions": {"users": {"includeUsers": ["All"],
                                     "excludeGroups": [company.emergency] if company.emergency else []},
                           "applications": {"includeUserActions": [engine.REGISTER]},
                           "clientAppTypes": ["all"],
                           "locations": {"includeLocations": ["All"], "excludeLocations": ["AllTrusted"]}},
            "grantControls": {"operator": "OR", "builtInControls": ["mfa"]}}


def rules_for(exports: dict, company, choice) -> list:
    """The rules as they stand on Monday morning. choice None: as they stand today."""
    policies = copy.deepcopy(exports["policies"]["value"])
    if choice is None:
        return policies
    monday = next(p for p in policies if p["displayName"] == MONDAY_RULE)
    monday["state"] = "enabled"
    if choice == "ready":
        monday["conditions"]["users"]["includeUsers"] = _ready_ids(company)
    if choice == "site":
        policies.append(_setup_rule(company))
    return policies


def _cause(account, result, monday):
    if not account.listed or result["unjudged"]:
        return "cannot_tell"
    if account.emergency:
        return "emergency"
    if account.program:
        return "program"
    if account.shared:
        return "shared"
    if not account.signins and not account.registered:
        return "unused"
    if account.registered and not account.capable:
        return "blocked_method"
    if account.old_program and result["user"] != "yes":
        return "old_program"
    left_out = not account.company.covers_user(monday, account.id)
    if result["stranger"] == "yes" and (left_out or account.registered):
        return "left_out"
    if result["stranger"] != "yes" and result["user"] == "no":
        return "away"
    if result["stranger"] != "yes" and result["user"] == "unknown":
        return "cannot_tell"
    return "claimable"


def _export_line(account):
    if not account.listed:
        return f"Sign-ins only: {len(account.signins)} in 30 days, no line in the accounts export."
    if account.reg is None:
        return "No line in the export of who has set up a second step."
    keep = ("userPrincipalName", "userType", "isAdmin", "isMfaRegistered", "isMfaCapable", "methodsRegistered")
    return json.dumps({k: account.reg.get(k) for k in keep})


def _people(account):
    return account.devices if account.shared else 1


def _rows(found, choice):
    rows = []
    for cause, (title, why, fix, owner, when, base, per, keys, links) in CAUSES.items():
        members = [(a, r) for a, r, c in found if c == cause]
        if not members:
            continue
        number = len(members)
        opened = sum(r["stranger"] == "yes" for _, r in members)
        out = sum(r["user"] == "no" for _, r in members)
        unsure = sum("unknown" in (r["stranger"], r["user"]) for _, r in members)
        # A row that only fixes an open door costs no key for accounts that are already shut.
        key_count = keys if cause == "shared" else keys * number
        hours = base + per * number
        # Accounts outside Monday's rule are the ones this choice puts off to day 30.
        if choice == "ready" and cause in LATER_WHEN_READY:
            when = DAY_30
        rows.append({
            "cause": cause, "title": title, "why": why, "fix": fix, "owner": owner, "when": when,
            "count": number, "open": opened, "outside": out, "unknown": unsure,
            "kind": "open" if opened else "outside" if out else "unknown",
            "people": sum(_people(a) for a, r in members if not a.program),
            "machines": sum(a.program for a, _ in members),
            "hours": hours, "cost": round(hours * HOUR_DOLLARS + key_count * KEY_DOLLARS),
            "sources": links,
            "accounts": [{"name": a.name, "upn": a.upn, "stranger": r["stranger"], "user": r["user"],
                          "stranger_why": r["stranger_why"], "user_why": r["user_why"], "line": _export_line(a)}
                         for a, r in sorted(members, key=lambda m: (m[0].name, m[0].upn))],
        })
    rows.sort(key=lambda r: (r["cause"] != "emergency" or not r["open"], -r["open"], -r["outside"], -r["unknown"]))
    return rows


def run(exports: dict, choice: str) -> dict:
    if choice not in CHOICES:
        raise ValueError(choice)
    company = engine.Company(exports)
    monday_rules = rules_for(exports, company, choice)
    today_rules = rules_for(exports, company, None)
    monday = next(p for p in monday_rules if p["displayName"] == MONDAY_RULE)
    # The exception groups count as leaving out; an account merely not yet ready is not "left out".
    as_written = _monday_rule(exports)
    idents = list(company.users) + [i for i in company.signins if i not in company.users]
    accounts, today, found = {}, {}, []
    counts = dict(open_today=0, open_monday=0, outside_people=0, outside_machines=0, unknown=0)
    ready = dict(called_ready=0, still_open=0)
    for ident in idents:
        a = engine.Account(company, ident)
        now = engine.answer(a, today_rules)
        result = engine.answer(a, monday_rules)
        today[a.upn] = now["stranger"]
        accounts[a.upn] = dict(result, name=a.name, upn=a.upn, enabled=a.enabled, registered=a.registered,
                               admin=a.admin)
        counts["open_today"] += now["stranger"] == "yes"
        counts["open_monday"] += result["stranger"] == "yes"
        if result["user"] == "no" and a.enabled:
            if a.program:
                counts["outside_machines"] += 1
            else:
                counts["outside_people"] += _people(a)
        unsure = "unknown" in (result["stranger"], result["user"])
        counts["unknown"] += unsure
        if a.capable and a.enabled:
            ready["called_ready"] += 1
            ready["still_open"] += now["stranger"] == "yes"
        if a.enabled and (result["stranger"] != "no" or result["user"] != "yes"):
            found.append((a, result, _cause(a, result, as_written)))
    return {
        "choice": choice, "choice_name": CHOICE_NAMES[choice], "counts": counts, "rows": _rows(found, choice),
        "ready": ready, "accounts": accounts, "today": today, "total_accounts": len(company.users),
        "admins_who_get_in": sum(a["admin"] and a["user"] == "yes" for a in accounts.values()),
        "rule_state": monday["state"], "fingerprint": fingerprint(exports, choice), "assumed": ASSUMED,
    }


def _handed_out(exports, company, choice):
    policies, notes = [], {}
    monday = copy.deepcopy(_monday_rule(exports))
    monday.pop("id", None)
    monday["state"] = REPORT_ONLY
    if choice == "ready":
        first = copy.deepcopy(monday)
        first["displayName"] = f"{MONDAY_RULE}: ready on Monday"
        first["conditions"]["users"]["includeUsers"] = _ready_ids(company)
        monday["displayName"] = f"{MONDAY_RULE}: everyone by day 30"
        policies.append(first)
        notes[monday["displayName"]] = "Switch this on by day 30, not on Monday."
    policies.append(monday)
    if choice == "site":
        setup = _setup_rule(company)
        setup["state"] = REPORT_ONLY
        policies.append(setup)
        notes[SETUP_RULE] = REPORT_ONLY_NOTE
    return policies, notes


def approve(exports: dict, choice: str, checked: str) -> dict:
    result = run(exports, choice)
    if checked != result["fingerprint"]:
        raise Refused("The choice or the exports changed after the check. Check Monday again.")
    if not result["admins_who_get_in"]:
        raise Refused("No administrator could get in on Monday. Fix one administrator account first.")
    company = engine.Company(exports)
    steps = {BEFORE: [("Switch on the rule for Monday", "identity admin", 1.0, None)], DAY_30: [],
             DAY_90: [("Take fresh exports and check again, including what runs once a quarter",
                       "head of IT", 4.0, None)]}
    if choice == "site":
        steps[BEFORE].append(("Add the rule for setting up a second step", "identity admin", 1.0, None))
    if choice == "ready":
        steps[DAY_30].append(("Switch the rule on for everyone else", "identity admin", 1.0, None))
    for row in result["rows"]:
        label = f"{row['title']} ({row['count']} account{'s' if row['count'] != 1 else ''}). {row['fix']}"
        steps[row["when"]].append((label, row["owner"], row["hours"], row["cost"]))
    dates = {BEFORE: f"Before Monday, by {MONDAY - timedelta(days=3)}", DAY_30: f"By day 30, {MONDAY + timedelta(30)}",
             DAY_90: f"By day 90, {MONDAY + timedelta(90)}"}
    lines = [f"Monday's list: second sign-in step from Monday {MONDAY}",
             f"Choice: {CHOICE_NAMES[choice]}", "Made-up company and accounts. Nothing is connected to Microsoft.", ""]
    total_hours = total_cost = 0
    for when, items in steps.items():
        lines.append(dates[when])
        for label, owner, hours, cost in items:
            cost = round(hours * HOUR_DOLLARS) if cost is None else cost
            total_hours, total_cost = total_hours + hours, total_cost + cost
            lines.append(f"- {label.rstrip('.')}. Owner: {owner}. {hours:g} h, {cost} dollars.")
        lines.append("")
    lines += [f"Total: {total_hours:g} hours, {total_cost} dollars. {ASSUMED}", "", "Knowingly left open on Monday:"]
    left = [r for r in result["rows"] if r["when"] != BEFORE and (r["open"] or r["outside"])]
    # What the Monday list fixes beforehand is not "left open"; what it cannot reach in time is.
    lines += [f"- {r['title']}: {r['open']} open to a stolen password, {r['outside']} outside" for r in left] or [
        "- nothing"]
    lines += ["", "The rules file is in report-only and has not been tried on a real tenant.",
              f"Fingerprint of choice and exports: {result['fingerprint']}"]
    policies, notes = _handed_out(exports, company, choice)
    return {"fingerprint": result["fingerprint"], "text": "\n".join(lines), "rules": policies, "notes": notes}
