"""Joiner / mover / leaver planning. Entitlements come from the role table in data.py; the model never
decides who gets what."""
from __future__ import annotations

from . import data

API = {
    "okta": {
        "add": "PUT /api/v1/groups/{g}/users/{u}",
        "remove": "DELETE /api/v1/groups/{g}/users/{u}",
        "suspend": "POST /api/v1/users/{u}/lifecycle/suspend",
        "sessions": "DELETE /api/v1/users/{u}/sessions",
        "factors": "POST /api/v1/users/{u}/lifecycle/reset_factors",
    },
    "google": {
        "add": "POST /admin/directory/v1/groups/{g}/members",
        "remove": "DELETE /admin/directory/v1/groups/{g}/members/{u}",
        "signout": "POST /admin/directory/v1/users/{u}/signOut",
        "suspend": "PUT /admin/directory/v1/users/{u}  {suspended: true}",
        "transfer": "POST /admin/datatransfer/v1/transfers",
    },
    "slack": {"add": "POST /api/conversations.invite", "remove": "POST /api/conversations.kick",
              "deactivate": "PATCH /scim/v2/Users/{u}  {active: false}"},
    "zoom": {"add": "POST /v2/users", "remove": "DELETE /v2/users/{u}?action=disassociate"},
    "atlassian": {"add": "POST /rest/api/3/group/user", "remove": "DELETE /rest/api/3/group/user",
                  "disable": "POST /users/{u}/manage/lifecycle/disable"},
    "aws": {"add": "iam:AddUserToGroup (via SSO permission set)", "remove": "iam:RemoveUserFromGroup"},
    "gcp": {"add": "POST /v1/projects/{p}:setIamPolicy", "remove": "POST /v1/projects/{p}:setIamPolicy"},
    "mdm": {"enroll": "POST /api/v2/systemusers/{u}/associations", "lock": "POST /api/v2/commands  {lock}",
            "wipe": "POST /api/v2/commands  {erase}"},
}


def _vkey(v: str) -> tuple:
    return tuple(int(x) for x in v.split(".") if x.isdigit())


def os_ok(os: str, version: str) -> bool:
    return _vkey(version) >= _vkey(data.MIN_OS[os])


def _step(n: int, system: str, action: str, call: str, **kw) -> dict:
    return {"n": n, "system": system, "action": action, "call": call, "sent": False, **kw}


def role_groups(role: str) -> dict[str, list[str]]:
    return data.ROLES[role]


def plan_join(name: str, role: str, country: str, start: str, device_stock: dict | None = None) -> dict:
    if role not in data.ROLES:
        raise ValueError(f"unknown role {role!r}")
    stock = dict(data.STOCK if device_stock is None else device_stock)
    steps: list[dict] = []
    n = 1

    def add(*a, **k):
        nonlocal n
        steps.append(_step(n, *a, **k))
        n += 1

    add("okta", "create user and assign role groups", API["okta"]["add"],
        groups=role_groups(role).get("okta", []))
    add("google", "create account and mailing-list groups", API["google"]["add"],
        groups=role_groups(role).get("google", []))
    add("slack", "invite to channels", API["slack"]["add"], groups=role_groups(role).get("slack", []))
    for app in sorted(data.LICENSED & set(role_groups(role))):
        add(app, "assign licence and groups", API[app]["add"], groups=role_groups(role)[app])

    have = stock.get(country, 0)
    days = data.SHIPPING_DAYS.get(country, 14)
    notes = []
    if country in data.CUSTOMS:
        notes.append("customs paperwork needed; ship early")
    if have == 0:
        notes.append(f"no stock in {country}: procure and ship from the nearest hub")
        days += 7
    ship_by = _minus_days(start, days)
    add("mdm", "enrol device (encryption, OS floor, screen lock profile)", API["mdm"]["enroll"],
        ship_by=ship_by, transit_days=days, notes=notes)
    gated = {a: g for a, g in role_groups(role).items() if a in data.SENSITIVE}
    for app, groups in gated.items():
        add(app, "grant after device is compliant and a hardware key is enrolled", API[app]["add"],
            groups=groups, after="device_compliant")
    warnings = []
    if ship_by < data.TODAY:
        warnings.append(f"ship-by date {ship_by} is already past: start date {start} is at risk")
    return {"kind": "join", "subject": name, "role": role, "country": country, "start": start,
            "steps": steps, "approvals": [], "warnings": warnings}


def plan_move(user: dict, new_role: str) -> dict:
    if new_role not in data.ROLES:
        raise ValueError(f"unknown role {new_role!r}")
    new = data.ROLES[new_role]
    steps: list[dict] = []
    n = 1
    removed: list[tuple[str, str]] = []
    for app, groups in user["apps"].items():
        for g in groups:
            if g not in new.get(app, []):
                removed.append((app, g))
    added = [(app, g) for app, groups in new.items() for g in groups if g not in user["apps"].get(app, [])]
    removed.sort(key=lambda x: (x[0] not in data.SENSITIVE and x[1] not in data.SENSITIVE_GROUPS, x))
    for app, g in removed:
        priv = app in data.SENSITIVE or g in data.SENSITIVE_GROUPS
        steps.append(_step(n, app, f"remove {g}", API[app]["remove"], group=g, privileged=priv,
                           when="immediately" if priv else "on role change date"))
        n += 1
    approvals = []
    for app, g in added:
        sens = app in data.SENSITIVE or g in data.SENSITIVE_GROUPS
        steps.append(_step(n, app, f"add {g}", API[app]["add"], group=g,
                           after="owner_approval" if sens else None))
        n += 1
        if sens:
            approvals.append({"by": data.OWNERS[app], "reason": f"{g} on {app} is sensitive"})
    if user.get("role") == new_role:
        steps, approvals = [], []
    return {"kind": "move", "subject": user["name"], "from_role": user["role"], "to_role": new_role,
            "steps": steps, "approvals": _dedupe(approvals), "warnings": []}


def plan_leave(user: dict, involuntary: bool = False, device_lost: bool = False) -> dict:
    steps: list[dict] = []
    n = 1

    def add(*a, **k):
        nonlocal n
        steps.append(_step(n, *a, **k))
        n += 1

    held = user["apps"]
    privileged = any(a in data.SENSITIVE or g in data.SENSITIVE_GROUPS for a, gs in held.items() for g in gs)
    add("okta", "suspend user and clear sessions", API["okta"]["suspend"], also=API["okta"]["sessions"],
        when="before the person is told" if involuntary else "at end of last day")
    add("okta", "reset MFA factors", API["okta"]["factors"])
    if "google" in held:
        add("google", "sign out everywhere", API["google"]["signout"])
        add("google", "transfer Drive and calendar ownership to the manager", API["google"]["transfer"],
            to=user.get("manager"))
        add("google", "suspend account", API["google"]["suspend"])
    if "slack" in held:
        add("slack", "deactivate account", API["slack"]["deactivate"])
    for app in sorted(data.LICENSED & set(held)):
        add(app, "remove and reclaim licence", API[app]["remove"])
    for app in sorted(data.SENSITIVE & set(held)):
        add(app, "remove from all groups, then review access keys and recent activity", API[app]["remove"])
    admin = sorted({g for gs in held.values() for g in gs} & data.SENSITIVE_GROUPS)
    if admin:
        add("okta", "rotate shared admin credentials and API tokens the person could see", "manual runbook",
            groups=admin)
    if user.get("device"):
        if device_lost or involuntary:
            add("mdm", "lock now, wipe on lost report or after 3 days unreturned", API["mdm"]["lock"],
                wipe=API["mdm"]["wipe"] if device_lost else None)
        else:
            add("mdm", "prepaid return label, wipe on receipt", API["mdm"]["lock"])
    approvals = []
    if privileged:
        approvals.append({"by": "security", "reason": "person held privileged access"})
    if involuntary:
        approvals.append({"by": "people_ops", "reason": "involuntary exit"})
    warn = []
    if user.get("status") == "terminated":
        warn.append("already terminated: this is a clean-up plan, access should have gone at the end date")
    return {"kind": "leave", "subject": user["name"], "involuntary": involuntary, "steps": steps,
            "approvals": approvals, "warnings": warn}


def check_access(user: dict, app: str, group: str) -> dict:
    """Decision for an access request against the role table. Returns allow / approve / deny."""
    if app not in data.APPS:
        return {"decision": "deny", "reason": f"{app} is not a managed application"}
    if group in user["apps"].get(app, []):
        return {"decision": "deny", "reason": "already granted"}
    if group in data.ROLES[user["role"]].get(app, []):
        return {"decision": "allow", "reason": "within the role policy"}
    sens = app in data.SENSITIVE or group in data.SENSITIVE_GROUPS
    if sens:
        return {"decision": "approve", "approver": data.OWNERS[app],
                "reason": f"{group} on {app} is outside the {user['role']} role and sensitive: "
                          f"needs the {data.OWNERS[app]} owner, a compliant device and a hardware key"}
    return {"decision": "approve", "approver": "manager",
            "reason": f"{group} on {app} is outside the {user['role']} role: needs manager approval"}


def _dedupe(items: list[dict]) -> list[dict]:
    merged: dict[str, list[str]] = {}
    for i in items:
        merged.setdefault(i["by"], []).append(i["reason"])
    return [{"by": by, "reason": "; ".join(rs)} for by, rs in merged.items()]


def _minus_days(iso: str, days: int) -> str:
    from datetime import date, timedelta

    return (date.fromisoformat(iso) - timedelta(days=days)).isoformat()
