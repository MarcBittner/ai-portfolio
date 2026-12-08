"""HRIS-driven lifecycle: desired access from role rules, diff against the IdP, SCIM operations."""
from datetime import date

from itgd.tenant import AS_OF, BASE, DEPT_APPS, HRIS, IDP_USERS

LEAVER_SLA_DAYS = 1


def desired_apps(dept: str) -> list[str]:
    return sorted(set(BASE) | set(DEPT_APPS.get(dept, [])))


def _scim(op: str, uid: str, **kw) -> dict:
    return {"op": op, "user": uid, **kw}


def reconcile(hris=HRIS, idp=IDP_USERS, as_of: str = AS_OF) -> dict:
    today = date.fromisoformat(as_of)
    events, ops, seen = [], [], set()
    for uid, name, dept, title, status, term in hris:
        seen.add(uid)
        acct = idp.get(uid)
        want = desired_apps(dept)
        if status == "terminated":
            if acct and acct["status"] == "ACTIVE":
                lag = (today - date.fromisoformat(term)).days
                breach = lag > LEAVER_SLA_DAYS
                events.append({"kind": "leaver", "user": uid, "name": name, "detail":
                               f"terminated {term}, still ACTIVE {lag} days later with {', '.join(acct['apps'])}",
                               "sla_breach": breach, "severity": "critical" if breach else "medium"})
                ops.append(_scim("deactivate", uid, revoke=sorted(acct["apps"]), sessions="clear", tokens="revoke"))
            continue
        if not acct:
            events.append({"kind": "joiner", "user": uid, "name": name, "detail": f"{title} ({dept}) has no IdP account",
                           "sla_breach": False, "severity": "low"})
            ops.append(_scim("create", uid, department=dept, grant=want, enroll=["webauthn"]))
            continue
        have = set(acct["apps"])
        add, remove = sorted(set(want) - have), sorted(have - set(want))
        if add or remove:
            kind = "mover" if remove else "drift"
            events.append({"kind": kind, "user": uid, "name": name, "detail":
                           f"{dept}: add {add or '-'}, remove {remove or '-'}", "sla_breach": bool(remove),
                           "severity": "high" if remove else "low"})
            ops.append(_scim("patch", uid, grant=add, revoke=remove))
    for uid, acct in idp.items():
        if uid not in seen and not uid.startswith("bg"):
            events.append({"kind": "orphan", "user": uid, "name": uid, "detail":
                           f"active IdP account with no HRIS record, apps {', '.join(acct['apps'])}",
                           "sla_breach": True, "severity": "high"})
            ops.append(_scim("suspend", uid, reason="no HRIS record", review="manager"))
    return {"as_of": as_of, "events": events, "scim_ops": ops,
            "summary": {k: sum(e["kind"] == k for e in events) for k in ("joiner", "mover", "leaver", "orphan", "drift")}}
