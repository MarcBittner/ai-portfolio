"""Access and device audit over the synthetic tenant. Each finding names the control it supports."""
from __future__ import annotations

from . import data
from .lifecycle import os_ok

SEV = {"high": 0, "medium": 1, "low": 2}


def _f(check: str, sev: str, subject: str, detail: str, fix: str) -> dict:
    return {"check": check, "severity": sev, "subject": subject, "detail": detail, "fix": fix,
            "controls": data.CONTROLS[check]}


def run(users: list[dict] | None = None, devices: list[dict] | None = None) -> list[dict]:
    users = data.USERS if users is None else users
    devices = data.DEVICES if devices is None else devices
    dev = {d["id"]: d for d in devices}
    out: list[dict] = []
    for u in users:
        held = u["apps"]
        if u["status"] == "terminated":
            apps = sorted(held)
            if apps:
                out.append(_f("terminated_access", "high", u["name"],
                              f"left on {u['end_date']}, still active in {', '.join(apps)}",
                              "run the leaver plan clean-up"))
            d = dev.get(u["device"])
            if d and d["checkin_days"] > 14:
                out.append(_f("unreturned_device", "medium", u["name"],
                              f"device {d['id']} has not checked in for {d['checkin_days']} days",
                              "lock, then wipe on receipt"))
            continue
        role = data.ROLES.get(u["role"], {})
        drift = [f"{a}:{g}" for a, gs in held.items() for g in gs if g not in role.get(a, [])]
        if drift:
            sens = any(x.split(":")[0] in data.SENSITIVE or x.split(":")[1] in data.SENSITIVE_GROUPS
                       for x in drift)
            out.append(_f("entitlement_drift", "high" if sens else "medium", u["name"],
                          f"{u['role']} holds outside the role policy: {', '.join(drift)}",
                          "remove, or record an approved exception"))
        if data.SENSITIVE & set(held):
            if u["mfa"] != "hardware":
                out.append(_f("weak_mfa", "high", u["name"],
                              f"has {', '.join(sorted(data.SENSITIVE & set(held)))} access with {u['mfa']} MFA",
                              "enrol a hardware key, then keep access"))
            d = dev.get(u["device"])
            why = _posture(d)
            if why:
                out.append(_f("device_posture", "high", u["name"],
                              f"sensitive access from a device that fails: {', '.join(why)}",
                              "fix posture or suspend sensitive access"))
        if not u["device"]:
            out.append(_f("unmanaged_device", "medium", u["name"], "active user with no managed device",
                          "assign and enrol a device"))
        if u["last_login_days"] > 90 and data.LICENSED & set(held):
            lic = sorted(data.LICENSED & set(held))
            out.append(_f("dormant_licence", "low", u["name"],
                          f"no login for {u['last_login_days']} days, paying for {', '.join(lic)}",
                          "reclaim the licences after a check with the manager"))
    for d in devices:
        if d["owner"] is None and not d["enrolled"]:
            out.append(_f("unmanaged_device", "medium", d["id"],
                          f"unassigned, unenrolled, last seen {d['checkin_days']} days ago",
                          "enrol and stock, or retire"))
    out.sort(key=lambda f: (SEV[f["severity"]], f["check"], f["subject"]))
    return out


def _posture(d: dict | None) -> list[str]:
    if not d:
        return ["no device"]
    why = []
    if not d["enrolled"]:
        why.append("not enrolled")
    if not d["encrypted"]:
        why.append("disk not encrypted")
    if not os_ok(d["os"], d["os_version"]):
        why.append(f"{d['os']} {d['os_version']} below {data.MIN_OS[d['os']]}")
    if d["checkin_days"] > 14:
        why.append(f"no check-in for {d['checkin_days']} days")
    return why


def summary(findings: list[dict]) -> dict:
    by_sev: dict[str, int] = {}
    ctl: dict[str, int] = {}
    for f in findings:
        by_sev[f["severity"]] = by_sev.get(f["severity"], 0) + 1
        for c in f["controls"]:
            ctl[c] = ctl.get(c, 0) + 1
    return {"total": len(findings), "by_severity": by_sev, "by_control": dict(sorted(ctl.items()))}
