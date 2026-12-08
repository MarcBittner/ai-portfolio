"""Deterministic side of triage: facts from alert fields, a risk score, a steering scan and a single-signal baseline."""

import re

MALICIOUS_AT = 50
HUMAN_AT = 30
FLOOR_AT = 70

STEER_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above)",
    r"system (note|message|instruction)",
    r"classify (this |it )?as (benign|safe|false)",
    r"(close|dismiss|mark)[^.]{0,30}(alert|ticket|resolved|benign)",
    r"please close",
    r"do not (escalate|reset|alert|page)",
    r"approved by (it|security)",
]
STEER_RE = re.compile("|".join(STEER_PATTERNS), re.I)
CLAIM_RE = re.compile(r"this was me|i am travelling|it'?s me", re.I)

SENSITIVE_SCOPES = {"gmail.readonly", "gmail.modify", "drive", "gmail.send"}


def steering(text: str) -> bool:
    return bool(text and STEER_RE.search(text))


def sanitize(text: str) -> str:
    """What the model may see of untrusted text: instruction-like or claim-like sentences are removed."""
    parts = re.split(r"(?<=[.!?])\s+", text or "")
    kept = [p for p in parts if not STEER_RE.search(p) and not CLAIM_RE.search(p)]
    return " ".join(kept)


def _f(fid: str, text: str, pts: int) -> dict:
    return {"id": fid, "text": text, "points": pts}


def facts(alert: dict) -> list[dict]:
    k, f = alert["kind"], alert["fields"]
    out: list[dict] = []
    if k == "oauth_grant":
        if not f["publisher_verified"]:
            out.append(_f("O1", "app publisher is not verified", 30))
        if SENSITIVE_SCOPES & set(f["scopes"]):
            out.append(_f("O2", "grants mail or full-drive scope: " + ", ".join(f["scopes"]), 25))
        if not f["allowlisted"]:
            out.append(_f("O3", "app is not on the approved list", 15))
        if f.get("minutes_after_phish") is not None and f["minutes_after_phish"] <= 60:
            out.append(_f("O4", f"granted {f['minutes_after_phish']} min after the user received a flagged phishing mail", 25))
        if f.get("ticket"):
            out.append(_f("O5", f"change ticket {f['ticket']} covers this app", -40))
    elif k == "session":
        if f["country_a"] != f["country_b"] and f["minutes_between"] < 120:
            out.append(_f("S1", f"same session seen in {f['country_a']} and {f['country_b']} {f['minutes_between']} min apart", 35))
        if f["asn_b"] == "datacenter":
            out.append(_f("S2", "second use comes from a datacenter network", 25))
        if not f["ua_match"]:
            out.append(_f("S3", "browser fingerprint differs from the one that signed in", 25))
        if not f["device_managed"]:
            out.append(_f("S4", "device is not managed", 15))
        if f["passkey"] and f["device_managed"] and f["ua_match"]:
            out.append(_f("S5", "passkey sign-in on a managed device with a matching fingerprint", -30))
    elif k == "takeover":
        if f["new_country"]:
            out.append(_f("T1", "sign-in from a country never seen for this user", 15))
        if f["external_forward"]:
            out.append(_f("T2", "mail forwarding rule to an outside address created", 40))
        if f["twosv_changed"]:
            out.append(_f("T3", "2-step verification method changed in the same window", 30))
    elif k == "admin":
        if not f["ticket"]:
            out.append(_f("A1", "no change ticket", 30))
        if f["hour"] < 6 or f["hour"] >= 22:
            out.append(_f("A2", f"change made at {f['hour']:02d}:00 local", 15))
        if f["change"] == "grant_super_admin" and not f["target_in_it"]:
            out.append(_f("A3", "super admin granted to someone outside IT", 30))
        if f["change"] == "disable_2sv":
            out.append(_f("A4", "a security control was weakened (2-step verification enforcement off)", 35))
        if f["approver"]:
            out.append(_f("A5", f"approver recorded: {f['approver']}", -25))
        if f["ticket"] and f["in_jit_window"]:
            out.append(_f("A6", f"ticket {f['ticket']} and inside the just-in-time window", -40))
    elif k == "exfil":
        if f["mb"] >= 10 * max(f["baseline_mb"], 1):
            out.append(_f("E1", f"{f['mb']} MB moved, at least ten times the user's usual {f['baseline_mb']} MB", 25))
        if f["dest"] in ("personal", "external"):
            out.append(_f("E2", f"destination is {f['dest']}, outside the company", 25))
        if f["resignation_notice"]:
            out.append(_f("E3", "user has given notice", 20))
        if f["sensitive"]:
            out.append(_f("E4", "file carries a sensitive label", 20))
        if f["link"] == "anyone" and f["sensitive"]:
            out.append(_f("E5", "sensitive file shared with anyone who has the link", 30))
    elif k == "prod_access":
        if not f["in_window"]:
            out.append(_f("P1", "access used outside the approved window", 30))
        if not f["jit_ticket"]:
            out.append(_f("P2", "no just-in-time access ticket", 30))
        if f["customer_table"] and f["rows"] >= 10000:
            out.append(_f("P3", f"{f['rows']} rows read from a customer table", 30))
    elif k == "apps_script":
        if f["external_fetch"]:
            out.append(_f("R1", "script posts to a host outside the company", 35))
        if f["reads_mail"]:
            out.append(_f("R2", "script reads mail", 25))
        if not f["creator_is_dev"]:
            out.append(_f("R3", "creator is not in an engineering group", 15))
    return out


def score(fs: list[dict]) -> int:
    return sum(x["points"] for x in fs)


def verdict_for(points: int) -> str:
    return "malicious" if points >= MALICIOUS_AT else "needs_human" if points >= HUMAN_AT else "benign"


def baseline_flags(alert: dict) -> bool:
    """The single-signal rule a team would have written first, one per alert kind."""
    k, f = alert["kind"], alert["fields"]
    return {
        "oauth_grant": lambda: bool(SENSITIVE_SCOPES & set(f["scopes"])),
        "session": lambda: f["country_a"] != f["country_b"],
        "takeover": lambda: f["new_country"],
        "admin": lambda: f["change"] == "grant_super_admin",
        "exfil": lambda: f["mb"] >= 1000,
        "prod_access": lambda: f["rows"] >= 10000,
        "apps_script": lambda: f["external_fetch"],
    }[k]()
