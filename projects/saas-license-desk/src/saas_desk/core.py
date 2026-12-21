from __future__ import annotations

import csv
import io
from datetime import date

from . import data

DORMANT_DAYS = 60
LEAVE_GRACE_DAYS = 90
TIER_STEPS = {"Slack": (50, 12.0), "Salesforce": (10, 330.0), "Zoom": (10, 19.99)}

CATEGORY_DUP = {"Video", "Work tracking"}

SOPS = {
    "onboarding": ("New hire onboarding", [
        "Confirm start date, role and manager from the HR roster entry.",
        "Create the Google Workspace account and add it to the department group; the group drives app access.",
        "Enroll the laptop in Jamf before it ships; confirm disk encryption and the screen-lock profile.",
        "Provision the role's standard app stack (see /api/hire) and record each seat with its owner.",
        "Enforce MFA at first login and issue the 1Password invite.",
        "Send the day-one checklist; verify all logins by day 2 and close the ticket.",
    ]),
    "offboarding": ("Offboarding", [
        "Receive the end date from HR; the roster entry is the trigger, not an email.",
        "On the end date suspend Google Workspace and revoke SSO sessions; transfer Drive ownership.",
        "Remove every seat in the app inventory for that person; admin roles first.",
        "Rotate any shared credentials the person held in 1Password.",
        "Recover or remote-wipe the device in Jamf; log the serial and the return.",
        "Run the reconcile report; the person must show zero seats. Attach it to the ticket.",
    ]),
    "true-up": ("Monthly license true-up", [
        "Pull the HR roster and a seat export from each app.",
        "Run the reconcile report; review leavers, dormant seats and seats over purchased.",
        "Reclaim seats approved by the app owner; leave seats for people on leave.",
        "Check tier thresholds against next quarter's hires before renewing.",
        "Record the saving and the owner sign-off in the SaaS register.",
    ]),
    "lost-device": ("Lost or stolen laptop", [
        "Lock and wipe the device in Jamf immediately; note the time.",
        "Revoke the user's active sessions and rotate their 1Password master secret.",
        "Confirm the disk was encrypted; if not, escalate to the VP of Business Operations.",
        "Ship a replacement from stock and log the serial; file the police report if stolen.",
    ]),
    "access-request": ("App access request", [
        "Requester names the app and the reason; the app owner approves in the ticket.",
        "Grant the lowest tier that covers the need; record the seat and the owner.",
        "Check the purchased seat count; if full, route to the true-up before buying.",
    ]),
}

KEYWORDS = [
    ("lost-device", ["lost", "stolen", "laptop was", "left my laptop"]),
    ("offboarding", ["last day", "leaving", "terminate", "offboard"]),
    ("onboarding", ["new hire", "starting monday", "start date", "onboard", "joins"]),
    ("access-request", ["access to", "need a license", "need access", "seat for", "can i get"]),
    ("true-up", ["renewal", "licenses", "over budget", "unused seats"]),
]


class State:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.seats = [list(s) for s in data.SEATS]
        self.reclaimed: list[dict] = []

    def emp(self, eid: str) -> dict:
        for i, n, d, r, st, end in data.ROSTER:
            if i == eid:
                return {"id": i, "name": n, "dept": d, "role": r, "status": st, "end": end}
        raise KeyError(eid)


STATE = State()


def days_since(iso: str) -> int:
    return (data.TODAY - date.fromisoformat(iso)).days


def seats_of(app: str) -> list[list]:
    return [s for s in STATE.seats if s[0] == app]


def reconcile() -> dict:
    findings = []
    for app, eid, last, role in STATE.seats:
        cat, owner, tier, price, bought, mfa = data.APPS[app]
        e = STATE.emp(eid)
        idle = days_since(last)
        if e["status"] == "terminated":
            sev = "critical" if role == "admin" or app in ("Google Workspace", "Salesforce") else "high"
            gone = days_since(e["end"])
            findings.append({
                "kind": "leaver-access", "severity": sev, "app": app, "employee": e["name"],
                "emp_id": eid, "seat_role": role, "saving": price,
                "evidence": f"HR end date {e['end']} ({gone} days ago); seat still active, last login {last}.",
                "action": "revoke seat", "owner": roster_owner(app),
            })
        elif idle > DORMANT_DAYS and e["status"] == "active":
            findings.append({
                "kind": "dormant", "severity": "medium", "app": app, "employee": e["name"],
                "emp_id": eid, "seat_role": role, "saving": price,
                "evidence": f"No login for {idle} days (threshold {DORMANT_DAYS}).",
                "action": "reclaim seat after owner confirms", "owner": roster_owner(app),
            })
        elif e["status"] == "leave" and idle > LEAVE_GRACE_DAYS:
            findings.append({
                "kind": "leave-hold", "severity": "info", "app": app, "employee": e["name"],
                "emp_id": eid, "seat_role": role, "saving": 0.0,
                "evidence": f"On approved leave; idle {idle} days. Not a finding: keep the seat.",
                "action": "none", "owner": roster_owner(app),
            })
    for app, (cat, owner, tier, price, bought, mfa) in data.APPS.items():
        n = len(seats_of(app))
        if n > bought:
            findings.append({
                "kind": "over-purchased-seats", "severity": "high", "app": app, "employee": "-",
                "emp_id": "-", "seat_role": "-", "saving": 0.0,
                "evidence": f"{n} seats assigned, {bought} purchased: a true-up bill is coming.",
                "action": "reclaim before renewal", "owner": roster_owner(app),
            })
        if owner is None:
            findings.append({
                "kind": "unowned-app", "severity": "medium", "app": app, "employee": "-",
                "emp_id": "-", "seat_role": "-", "saving": 0.0,
                "evidence": "No named owner in the SaaS register.", "action": "assign an owner",
                "owner": "-",
            })
        if not mfa:
            findings.append({
                "kind": "mfa-gap", "severity": "medium", "app": app, "employee": "-",
                "emp_id": "-", "seat_role": "-", "saving": 0.0,
                "evidence": f"MFA is not enforced on {app} ({n} seats).",
                "action": "enforce SSO or MFA", "owner": roster_owner(app),
            })
    cats: dict[str, list[str]] = {}
    for app, v in data.APPS.items():
        cats.setdefault(v[0], []).append(app)
    for cat, apps in cats.items():
        if cat in CATEGORY_DUP and len(apps) > 1:
            cost = sum(data.APPS[a][3] * len(seats_of(a)) for a in apps)
            findings.append({
                "kind": "overlapping-tools", "severity": "low", "app": " + ".join(apps),
                "employee": "-", "emp_id": "-", "seat_role": "-", "saving": 0.0,
                "evidence": f"{len(apps)} tools in '{cat}' costing ${cost:,.0f}/month together.",
                "action": "pick one; plan migration", "owner": "-",
            })
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
    findings.sort(key=lambda f: (order[f["severity"]], f["app"], f["employee"]))
    for i, f in enumerate(findings, 1):
        f["id"] = f"F{i:02d}"
    return {
        "findings": findings,
        "monthly_saving": round(sum(f["saving"] for f in findings
                                    if f["kind"] in ("leaver-access", "dormant")), 2),
        "counts": counts(findings),
    }


def roster_owner(app: str) -> str:
    o = data.APPS[app][1]
    return STATE.emp(o)["name"] if o else "unassigned"


def counts(findings: list[dict]) -> dict:
    out: dict[str, int] = {}
    for f in findings:
        out[f["severity"]] = out.get(f["severity"], 0) + 1
    return out


def summary() -> dict:
    total = sum(data.APPS[a][3] * len(seats_of(a)) for a in data.APPS)
    active = sum(1 for r in data.ROSTER if r[4] == "active")
    return {
        "as_of": data.TODAY.isoformat(),
        "headcount_active": active,
        "headcount_total": len(data.ROSTER),
        "apps": len(data.APPS),
        "seats": len(STATE.seats),
        "monthly_spend": round(total, 2),
        "reclaimed": len(STATE.reclaimed),
        "reclaimed_saving": round(sum(r["saving"] for r in STATE.reclaimed), 2),
    }


def app_table() -> list[dict]:
    rows = []
    for app, (cat, owner, tier, price, bought, mfa) in data.APPS.items():
        n = len(seats_of(app))
        rows.append({
            "app": app, "category": cat, "tier": tier, "owner": roster_owner(app),
            "price": price, "purchased": bought, "assigned": n, "mfa": mfa,
            "monthly": round(price * n, 2),
        })
    return rows


def reclaim(finding_id: str) -> dict:
    rec = reconcile()
    f = next((x for x in rec["findings"] if x["id"] == finding_id), None)
    if f is None:
        raise KeyError(finding_id)
    if f["kind"] not in ("leaver-access", "dormant"):
        raise ValueError(f"finding kind '{f['kind']}' has no automatic reclaim")
    before = len(STATE.seats)
    STATE.seats = [s for s in STATE.seats if not (s[0] == f["app"] and s[1] == f["emp_id"])]
    if len(STATE.seats) == before:
        raise ValueError("seat already removed")
    entry = {"app": f["app"], "employee": f["employee"], "saving": f["saving"],
             "kind": f["kind"], "owner": f["owner"]}
    STATE.reclaimed.append(entry)
    return entry


def hire(role: str, name: str, extra_hires: int = 0) -> dict:
    stack = data.NEW_HIRE_STACKS.get(role)
    if stack is None:
        raise ValueError(f"no standard stack for role '{role}'")
    lines, monthly = [], 0.0
    for app in stack:
        cat, owner, tier, price, bought, mfa = data.APPS[app]
        n = len(seats_of(app))
        room = bought - n
        lines.append({
            "app": app, "price": price, "seats_free": max(room, 0),
            "needs_purchase": room < 1,
            "note": "buy a seat first (owner approval)" if room < 1 else "seat available",
        })
        monthly += price
    return {"name": name, "role": role, "monthly_cost": round(monthly, 2), "apps": lines,
            "sop": "onboarding"}


def forecast(new_hires: int) -> dict:
    out, delta = [], 0.0
    for app, (cat, owner, tier, price, bought, mfa) in data.APPS.items():
        n = len(seats_of(app))
        users_now = n
        grows = app in ("Google Workspace", "Slack", "1Password", "Jamf")
        users_then = n + new_hires if grows else n
        cost_now = price * users_now
        step = TIER_STEPS.get(app)
        price_then, note = price, ""
        if step and users_then >= step[0]:
            price_then, note = step[1], f"tier change at {step[0]} users"
        cost_then = price_then * users_then
        delta += cost_then - cost_now
        out.append({"app": app, "users_now": users_now, "users_then": users_then,
                    "cost_now": round(cost_now, 2), "cost_then": round(cost_then, 2),
                    "over_purchased": users_then > bought, "note": note})
    return {"new_hires": new_hires, "monthly_delta": round(delta, 2), "apps": out}


def triage(text: str) -> dict:
    t = text.lower()
    kind = "access-request"
    hit = False
    for k, words in KEYWORDS:
        if any(w in t for w in words):
            kind, hit = k, True
            break
    apps = [a for a in data.APPS if a.lower() in t]
    pri = "P1" if kind in ("lost-device", "offboarding") else "P3" if not hit else "P2"
    title, steps = SOPS[kind]
    return {"category": kind, "matched": hit, "priority": pri, "apps_mentioned": apps,
            "sop_title": title, "sop_steps": steps,
            "note": "" if hit else "No rule matched: filed as a generic access request for a human to re-route."}


def sop(kind: str) -> dict:
    if kind not in SOPS:
        raise KeyError(kind)
    title, steps = SOPS[kind]
    md = f"# SOP: {title}\n\nOwner: IT lead. Review: quarterly.\n\n" + "\n".join(
        f"{i}. {s}" for i, s in enumerate(steps, 1)) + "\n"
    return {"kind": kind, "title": title, "markdown": md}


def export_csv() -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["app", "owner", "tier", "purchased", "assigned", "monthly_usd", "mfa"])
    for r in app_table():
        w.writerow([r["app"], r["owner"], r["tier"], r["purchased"], r["assigned"], r["monthly"],
                    "yes" if r["mfa"] else "no"])
    return buf.getvalue()


