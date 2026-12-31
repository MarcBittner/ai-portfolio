from datetime import date, timedelta

TODAY = date(2026, 12, 30)

GATES = {
    "tenant": "Move their people and laptops into our Microsoft 365 tenant",
    "cui": "Give them access to the GCC High enclave that holds CUI",
    "ot": "Let their remote access reach customer building systems",
}

ROLES = {"it": "IT manager of the acquired company", "director": "Director of Information Security", "executive": "Chief executive (authorizing)"}

# id: title, CSF 2.0 function, NIST SP 800-171 r2 requirement, likelihood, impact, gates blocked, owner, system record that proves the fix
_F = [
    ("mfa", "Administrators sign in with a password only", "Protect", "3.5.3", 3, 3, ("tenant", "cui", "ot"), "Their IT manager", "sign-in policy export showing MFA enforced on every administrator"),
    ("remote", "One shared password opens remote maintenance on customer controllers", "Protect", "3.7.5", 3, 3, ("ot",), "Their service lead", "remote access log with named accounts and a second factor"),
    ("vpn", "The VPN appliance is two critical patches behind", "Identify", "3.14.1", 3, 3, ("tenant", "ot"), "Their IT manager", "scanner result on the appliance with both patches present"),
    ("leavers", "Four former employees still have working accounts", "Protect", "3.9.2", 2, 3, ("tenant", "ot"), "Their HR and IT", "directory export with the four accounts disabled"),
    ("edr", "Fourteen laptops have no endpoint detection", "Detect", "3.14.2", 2, 3, ("tenant", "cui"), "Their IT manager", "endpoint console listing all laptops as reporting"),
    ("ai", "Staff paste customer drawings into a public AI assistant", "Govern", "3.1.20", 3, 2, ("cui",), "Their operations lead", "web filter rule export and the list of approved AI tools"),
    ("admin", "Every user is a local administrator", "Protect", "3.1.5", 2, 2, ("cui",), "Their IT manager", "device policy export with local administrator rights removed"),
    ("logs", "Sign-in and administrator logs are kept for seven days", "Detect", "3.3.1", 2, 2, ("cui",), "Their IT manager", "log store setting with one year of retention"),
    ("ssp", "No system security plan covers where federal drawings are stored", "Govern", "3.12.4", 2, 2, ("cui",), "Director of Information Security", "approved system security plan with its date and owner"),
    ("ir", "No written incident plan or call list", "Respond", "3.6.1", 2, 2, ("cui",), "Their operations lead", "approved plan and the record of one tabletop exercise"),
    ("backup", "Project file backups are unencrypted and never restored", "Recover", "3.8.9", 1, 3, (), "Their IT manager", "restore test record from an encrypted backup"),
    ("training", "No security awareness training on record", "Protect", "3.2.1", 1, 2, (), "Their HR", "training system completion report"),
]
FINDINGS = {f[0]: dict(zip(("id", "title", "function", "requirement", "likelihood", "impact", "gates", "owner", "proof"), f, strict=True)) for f in _F}

COMPANIES = {
    "harbor": {"name": "Harbor Controls (made up): 40 people, federal drawings", "closed": date(2026, 11, 16), "findings": tuple(FINDINGS)},
    "prairie": {"name": "Prairie Mechanical (made up): 18 people, no federal work", "closed": date(2026, 12, 14), "findings": ("mfa", "leavers", "edr", "logs", "backup", "training"), "no_cui": True},
}


def score(f):
    return f["likelihood"] * f["impact"]


def fix_days(f):
    return 30 if score(f) >= 6 else 90 if score(f) >= 3 else 180


def _refusal(f, role, days):
    if role != "executive":
        return f"{ROLES[role]} cannot accept a risk. Only the authorizing executive can; security advises."
    limit = 90 if score(f) >= 6 else 180
    if days > limit:
        return f"A risk scored {score(f)} of 9 can be accepted for at most {limit} days."
    return None


def review(company, actions):
    c = COMPANIES[company]
    state = {i: {"proven": False, "claimed": False, "accepted_until": None} for i in c["findings"]}
    refusal = None
    for a in actions:
        s = state.get(a["finding"])
        if s is None:
            continue
        refusal = None
        if a["kind"] == "statement":
            s["claimed"] = True
        elif a["kind"] == "record":
            s["proven"], s["accepted_until"] = True, None
        elif not s["proven"]:
            why = _refusal(FINDINGS[a["finding"]], a["role"], a["days"])
            if why:
                refusal = {"finding": a["finding"], "why": why}
            else:
                s["accepted_until"] = (TODAY + timedelta(days=a["days"])).isoformat()

    rows = []
    for i, s in state.items():
        f = FINDINGS[i]
        due = c["closed"] + timedelta(days=fix_days(f))
        status = "closed" if s["proven"] else "accepted" if s["accepted_until"] else "claimed" if s["claimed"] else "open"
        rows.append({**f, **s, "score": score(f), "due": due.isoformat(), "overdue": not s["proven"] and due < TODAY, "status": status, "gates": list(f["gates"])})
    rows.sort(key=lambda r: (-r["score"], r["due"], r["id"]))

    gates = []
    for gid, title in GATES.items():
        if gid == "cui" and c.get("no_cui"):
            gates.append({"id": gid, "title": title, "state": "not asked", "blockers": []})
            continue
        # An accepted risk may open the tenant or customer systems, never the CUI enclave.
        ok = {"closed"} if gid == "cui" else {"closed", "accepted"}
        blockers = [r["id"] for r in rows if gid in r["gates"] and r["status"] not in ok]
        leaning = any(gid in r["gates"] and r["status"] == "accepted" for r in rows)
        word = "blocked" if blockers else "open with accepted risk" if leaning else "open"
        gates.append({"id": gid, "title": title, "state": word, "blockers": blockers})

    totals = {
        "findings": len(rows),
        "closed": sum(r["status"] == "closed" for r in rows),
        "accepted": sum(r["status"] == "accepted" for r in rows),
        "overdue": sum(r["overdue"] for r in rows),
    }
    brief = [
        f"{c['name']}. Deal closed {c['closed'].isoformat()}; position on {TODAY.isoformat()}.",
        f"{totals['closed']} of {totals['findings']} findings are closed by a system record, {totals['accepted']} accepted by the executive, {totals['overdue']} past their fix date.",
    ] + [f"{g['title']}: {g['state']}" + (f", waiting on {len(g['blockers'])}." if g["blockers"] else ".") for g in gates if g["state"] != "not asked"]
    worst = next((r for r in rows if r["status"] in ("open", "claimed")), None)
    brief.append(f"Decide next: {worst['title']} (risk {worst['score']} of 9, {worst['owner']}, due {worst['due']})." if worst else "No finding is waiting for a fix or a decision.")
    return {"company": c["name"], "today": TODAY.isoformat(), "rows": rows, "gates": gates, "totals": totals, "brief": brief, "refusal": refusal}
