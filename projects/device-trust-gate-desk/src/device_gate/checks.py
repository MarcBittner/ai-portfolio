"""Posture checks and the sign-in decision. Plain code: the model never decides."""
from __future__ import annotations

from device_gate.data import APPS, AS_OF, MIN_OS, USERS

CHECKS = ("managed", "encryption", "edr", "os", "patch", "checkin")
REQUIRED = {
    1: ("managed", "encryption", "edr", "os", "patch", "checkin"),
    2: ("managed", "encryption", "edr", "os"),
    3: ("managed", "encryption"),
}
RANK = {"ok": 0, "soft": 1, "hard": 2}


def _ver(s: str) -> tuple[int, ...]:
    return tuple(int(p) for p in s.split("."))


def _os_ok(d: dict) -> bool:
    v = _ver(d["os"])
    return v[: len(MIN_OS[d["platform"]])] >= MIN_OS[d["platform"]]


def raw_status(d: dict) -> dict[str, dict]:
    """Status of each check on the device as reported, exceptions and leave ignored."""
    if not d["managed"]:
        return {"managed": {"status": "hard", "why": "not enrolled in an MDM"}}
    out = {"managed": {"status": "ok", "why": f"enrolled in {d['mdm']}"}}
    out["encryption"] = ({"status": "ok", "why": "disk encrypted"} if d["encrypted"]
                         else {"status": "hard", "why": "disk encryption is off"})
    edr = d["edr"]
    out["edr"] = ({"status": "ok", "why": "sensor reporting"} if edr == "healthy" else
                  {"status": "soft", "why": "sensor has not reported for 3+ days"} if edr == "stale"
                  else {"status": "hard", "why": "no EDR sensor installed"})
    min_os = ".".join(map(str, MIN_OS[d["platform"]]))
    out["os"] = ({"status": "ok", "why": f"{d['os']} meets {min_os}"} if _os_ok(d)
                 else {"status": "hard", "why": f"{d['os']} is below the minimum {min_os}"})
    p = d["patch_age"]
    out["patch"] = ({"status": "ok", "why": f"patched {p} days ago"} if p <= 30 else
                    {"status": "soft", "why": f"last patch {p} days ago (limit 30)"} if p <= 60
                    else {"status": "hard", "why": f"last patch {p} days ago (hard limit 60)"})
    c = d["checkin_days"]
    out["checkin"] = ({"status": "ok", "why": f"checked in {c} days ago"} if c <= 7 else
                      {"status": "soft", "why": f"no MDM check-in for {c} days (limit 7)"} if c <= 30
                      else {"status": "hard", "why": f"no MDM check-in for {c} days (hard limit 30)"})
    return out


def exception_for(t: dict, device: str, check: str) -> dict | None:
    for e in t["exceptions"]:
        if e["device"] == device and e["check"] == check and e["expires"] >= AS_OF:
            return e
    return None


def effective_status(t: dict, d: dict) -> dict[str, dict]:
    """Status used by the sign-in gate: a valid exception waives its check; leave does not."""
    out = raw_status(d)
    for name, s in out.items():
        ex = exception_for(t, d["id"], name)
        if ex and s["status"] != "ok":
            out[name] = {"status": "ok", "why": f"waived by {ex['id']} until {ex['expires']}",
                         "waived": ex["id"]}
    return out


def decide(t: dict, user: str, app: str) -> dict:
    if user not in USERS or app not in APPS:
        raise KeyError("unknown user or app")
    tier = APPS[app]["tier"]
    device = next((d for d in t["devices"] if d["owner"] == user), None)
    if app not in USERS[user]["apps"]:
        return {"user": user, "app": app, "tier": tier, "decision": "block", "device": None,
                "reasons": [{"check": "assignment", "status": "hard", "why": "app is not assigned to this user"}]}
    if device is None:
        return {"user": user, "app": app, "tier": tier, "decision": "block", "device": None,
                "reasons": [{"check": "managed", "status": "hard", "why": "no registered device"}]}
    st = effective_status(t, device)
    reasons = [{"check": c, **st[c]} for c in REQUIRED[tier] if c in st and st[c]["status"] != "ok"]
    worst = max((RANK[r["status"]] for r in reasons), default=0)
    decision = ("allow", "step_up", "block")[worst]
    return {"user": user, "app": app, "tier": tier, "decision": decision, "device": device["id"],
            "reasons": reasons}


def raw_findings(t: dict) -> list[dict]:
    """Coarse scanner: every non-ok check on every device."""
    out = []
    for d in t["devices"]:
        for name, s in raw_status(d).items():
            if s["status"] != "ok":
                out.append({"device": d["id"], "check": name, "status": s["status"], "why": s["why"]})
    return out


def verify(t: dict, f: dict) -> dict:
    """Second look at one finding against the leave record and the exceptions register."""
    d = next(x for x in t["devices"] if x["id"] == f["device"])
    ex = exception_for(t, d["id"], f["check"])
    if ex:
        return {"verdict": "rejected", "reason": f"valid exception {ex['id']} until {ex['expires']}: {ex['reason']}"}
    lv = t["leave"].get(d["owner"])
    if lv and f["check"] in ("checkin", "patch") and lv["until"] >= AS_OF:
        return {"verdict": "rejected",
                "reason": f"owner on approved leave until {lv['until']} ({lv['ref']}): device is off, re-check on return"}
    stale = next((e for e in t["exceptions"] if e["device"] == d["id"] and e["check"] == f["check"]), None)
    if stale:
        return {"verdict": "verified", "reason": f"exception {stale['id']} expired {stale['expires']}"}
    return {"verdict": "verified", "reason": "confirmed against the device record"}


def scan(t: dict, verifier: bool = True) -> list[dict]:
    res = []
    for f in raw_findings(t):
        v = verify(t, f) if verifier else {"verdict": "verified", "reason": "verifier skipped"}
        res.append({**f, **v})
    return res


def matrix(t: dict) -> list[dict]:
    return [decide(t, u, a) for u, v in USERS.items() for a in v["apps"]]
