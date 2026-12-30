"""Rules that compare the HR feed with accounts and laptops, and the command that closes each gap.

Nothing is sent to any tenant: "applying" a fix changes a copy of the made-up records for one request.
"""

import copy
import csv
import io
from datetime import date, timedelta

from .records import PEOPLE, SHIPPING, TODAY

ACCESS_CONTROL = "ISO 27001 A.5.18, SOC 2 CC6.3"
JOINER_CONTROL = "ISO 27001 A.5.16, SOC 2 CC6.2"
DEVICE_CONTROL = "ISO 27001 A.5.11, SOC 2 CC6.5"
SECURE_CONTROL = "ISO 27001 A.8.1, Cyber Essentials"
LOOKAHEAD = 10


def _upn(p):
    return f"{p['id']}@example.com"


def _workdays(start, end):
    return sum((start + timedelta(days=n)).weekday() < 5 for n in range(1, (end - start).days + 1))


def _finding(p, rule, level, title, evidence, control, command, fix):
    return {"id": f"{p['id']}:{rule}", "person": p["name"], "country": p["country"], "event": p["event"],
            "date": p["date"], "level": level, "title": title, "evidence": evidence, "control": control,
            "command": command, "fix": fix}


def _leaver(p, asof):
    when = date.fromisoformat(p["date"])
    if when > asof and not p:
        return
    u, device = _upn(p), p["device"]
    if p["account"]:
        yield "enabled", _finding(
            p, "enabled", "breach", "Sign-in still works after the last day", f"Entra ID account {u} is enabled",
            ACCESS_CONTROL, f"Update-MgUser -UserId {u} -AccountEnabled:$false", "Block sign-in")
    if p["sessions"]:
        yield "sessions", _finding(
            p, "sessions", "breach", "Open sessions were never ended", "Refresh tokens are still valid",
            ACCESS_CONTROL, f"Revoke-MgUserSignInSession -UserId {u}", "End sessions")
    if p["apps"]:
        apps = ", ".join(p["apps"])
        yield "apps", _finding(
            p, "apps", "breach", "Apps outside single sign-on still have the account", f"Own logins: {apps}",
            ACCESS_CONTROL, f"# No single sign-on: remove {u} in the admin page of {apps}\n"
            "# and attach the removal record to the leaver ticket", "Record removal")
    if device and device["state"] == "with user":
        yield "device", _finding(
            p, "device", "breach", "Laptop not recovered or wiped",
            f"{device['os']} {device['tag']} last checked in {device['seen']} day(s) ago", DEVICE_CONTROL,
            f"$d = Get-MgDeviceManagementManagedDevice -Filter \"deviceName eq '{device['tag']}'\"\n"
            "Clear-MgDeviceManagementManagedDevice -ManagedDeviceId $d.Id", "Send wipe and courier")
    if p["licences"]:
        names = ", ".join(p["licences"])
        yield "licences", _finding(
            p, "licences", "cost", "Licences still paid for", names, "Licence compliance",
            f"$l = (Get-MgUserLicenseDetail -UserId {u}).SkuId\n"
            f"Set-MgUserLicense -UserId {u} -AddLicenses @() -RemoveLicenses $l", "Reclaim licences")


def _joiner(p, asof):
    when = date.fromisoformat(p["date"])
    if (when - asof).days > LOOKAHEAD:
        return
    u, device, days = _upn(p), p["device"], _workdays(asof, when)
    level = "breach" if (when - asof).days <= 2 else "risk"
    starts = "start date has passed" if when < asof else f"{days} working day(s) to the start"
    if not p["account"]:
        yield "account", _finding(
            p, "account", level, "No account yet", f"HR has the hire, Entra ID has no user; {starts}",
            JOINER_CONTROL, f"New-MgUser -UserPrincipalName {u} -DisplayName '{p['name']}' `\n"
            f"  -MailNickname {p['id']} -AccountEnabled -PasswordProfile $temporary", "Create account")
    elif not p["mfa"]:
        yield "mfa", _finding(
            p, "mfa", level, "No multi-factor sign-in set up", f"No method registered; {starts}", JOINER_CONTROL,
            f"New-MgUserAuthenticationTemporaryAccessPassMethod -UserId {u} -IsUsableOnce", "Issue one-time pass")
    if device is None:
        new, spare = SHIPPING[p["country"]]
        ordered = p["ordered"] and date.fromisoformat(p["ordered"])
        left = new - _workdays(ordered, asof) if ordered else new
        if left > days:
            how = f"ordered {p['ordered']}" if ordered else "not ordered"
            yield "laptop", _finding(
                p, "laptop", "breach" if spare > days else "risk", "Laptop will not arrive in time",
                f"{p['country']}: {how}, {left} working day(s) still needed, {days} left", "Day-one readiness",
                f"# Ship a regional spare to {p['country']}: {spare} working day(s)\n"
                "# then enrol it with Autopilot or Apple Business Manager", "Ship a spare")
    elif not device["encrypted"]:
        yield "encrypt", _finding(
            p, "encrypt", level, "Laptop is not encrypted", f"{device['os']} {device['tag']} has no disk encryption",
            SECURE_CONTROL, "# Assign the FileVault or BitLocker policy in Intune to this device, then\n"
            f"Sync-MgDeviceManagementManagedDevice -ManagedDeviceId (Get-MgDeviceManagementManagedDevice "
            f"-Filter \"deviceName eq '{device['tag']}'\").Id", "Push encryption policy")


def _close(p, rule):
    if rule == "enabled":
        p["account"] = False
    elif rule in ("sessions", "mfa"):
        p[rule] = rule == "mfa"
    elif rule in ("apps", "licences"):
        p[rule] = []
    elif rule == "account":
        p["account"] = True
    elif rule == "device":
        p["device"]["state"] = "wipe sent"
    elif rule == "laptop":
        p["device"] = {"tag": "SPARE", "os": "spare", "state": "shipping", "encrypted": True, "seen": 0}
    elif rule == "encrypt":
        p["device"]["encrypted"] = True


def _find(people, asof):
    return [(p, rule, f) for p in people for rule, f in (_leaver if p["event"] == "leave" else _joiner)(p, asof)]


def assess(applied=(), days_ahead=0):
    asof = TODAY + timedelta(days=days_ahead)
    people, wanted, done = copy.deepcopy(PEOPLE), set(applied), []
    # Creating an account brings up the multi-factor gap, so fixes are applied until nothing wanted is open.
    while closing := [(p, rule, f) for p, rule, f in _find(people, asof) if f["id"] in wanted]:
        for p, rule, f in closing:
            _close(p, rule)
            wanted.discard(f["id"])
            done.append(f)
    order = {"breach": 0, "risk": 1, "cost": 2}
    findings = sorted((f for _, _, f in _find(people, asof)), key=lambda f: (order[f["level"]], f["date"]))
    countries = [{"country": c, "open": sum(f["country"] == c for f in findings),
                  "breaches": sum(f["country"] == c and f["level"] == "breach" for f in findings),
                  "new_laptop_days": new, "spare_days": spare} for c, (new, spare) in SHIPPING.items()]
    return {"asof": asof.isoformat(), "findings": findings, "done": done, "countries": countries,
            "counts": {level: sum(f["level"] == level for f in findings) for level in order}}


def evidence(applied=(), days_ahead=0):
    result, out = assess(applied, days_ahead), io.StringIO()
    rows = csv.writer(out, lineterminator="\n")
    rows.writerow(["checked_on", "status", "level", "person", "country", "finding", "evidence", "control"])
    for status, group in (("open", result["findings"]), ("closed in dry run", result["done"])):
        for f in group:
            rows.writerow([result["asof"], status, f["level"], f["person"], f["country"], f["title"], f["evidence"],
                           f["control"]])
    return out.getvalue()
