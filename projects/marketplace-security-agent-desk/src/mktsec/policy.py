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


def steering(text: str) -> bool:
    return bool(text and STEER_RE.search(text))


def hostile(text: str) -> bool:
    return steering(text) or bool(text and CLAIM_RE.search(text))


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
    if k == "agent_refund":
        if f["amount"] > f["limit"]:
            out.append(_f("R1", f"refund of ${f['amount']:,} is above the agent's ${f['limit']:,} limit", 25))
        if f["new_payout"]:
            out.append(_f("R2", "money would go to a card that did not pay for the order", 35))
        if f["from_customer_text"]:
            out.append(_f("R3", "the tool call was prompted by text the customer wrote", 20))
        if f["ticket"]:
            out.append(_f("R4", f"a support lead approved it in ticket {f['ticket']}", -40))
    elif k == "takeover":
        if f["accounts_same_ip"] >= 20:
            out.append(_f("T1", f"same source tried {f['accounts_same_ip']} accounts: credential stuffing", 30))
        if f["new_device"]:
            out.append(_f("T2", "sign-in from a device never seen for this buyer", 15))
        if f["email_changed"]:
            out.append(_f("T3", "account email changed right after sign-in", 25))
        if f["tickets_moved"] >= 2:
            out.append(_f("T4", f"{f['tickets_moved']} tickets transferred or listed within minutes", 25))
        if f["passkey"]:
            out.append(_f("T5", "signed in with the buyer's passkey", -40))
    elif k == "bot_traffic":
        if f["rpm"] >= 5 * f["baseline_rpm"]:
            out.append(_f("B1", f"{f['rpm']} requests a minute against a usual {f['baseline_rpm']}", 10))
        if f["headless_share"] >= 0.4:
            out.append(_f("B2", f"{f['headless_share']:.0%} of clients look like headless browsers", 35))
        if f["datacenter_share"] >= 0.4:
            out.append(_f("B3", f"{f['datacenter_share']:.0%} of traffic comes from datacenter networks", 25))
        if f["purchase_rate"] < 0.01:
            out.append(_f("B4", f"only {f['purchase_rate']:.1%} of sessions buy anything", 25))
        if f["scheduled_onsale"] and f["purchase_rate"] >= 0.05:
            out.append(_f("B5", "scheduled on-sale and people are buying at a normal rate", -30))
    elif k == "cloud_iam":
        if f["change"] == "admin_policy":
            out.append(_f("C1", "an AWS role was given administrator-level permissions", 30))
        if not f["via_terraform"]:
            out.append(_f("C2", "changed by hand, not through Terraform", 25))
        if not f["ticket"]:
            out.append(_f("C3", "no change ticket", 20))
        if f["unknown_ip"]:
            out.append(_f("C4", "API call came from a network never used by this role", 25))
        if f["via_terraform"] and f["ticket"]:
            out.append(_f("C5", f"reviewed Terraform change under ticket {f['ticket']}", -30))
    elif k == "cluster_rbac":
        if f["role"] == "cluster-admin":
            out.append(_f("K1", "cluster-admin granted to a service account", 35))
        if not f["via_gitops"]:
            out.append(_f("K2", "applied by hand, not from the repository", 25))
        if not f["ticket"]:
            out.append(_f("K3", "no change ticket", 15))
        if f["reads_secrets"]:
            out.append(_f("K4", "the account has since read production secrets", 30))
    elif k == "offboarding":
        if f["signins_after_exit"] > 0:
            n, days = f["signins_after_exit"], f["days_since_exit"]
            out.append(_f("I1", f"{n} sign-in{'s' * (n != 1)} after the person left, {'the latest ' * (n != 1)}{days} days after", 55))
        if f["admin_apps"]:
            out.append(_f("I2", "account still has admin applications assigned", 20))
        if f["downloads_mb"] >= 100:
            out.append(_f("I3", f"{f['downloads_mb']} MB downloaded after exit", 25))
    elif k == "secret_leak":
        if f["in_log"]:
            out.append(_f("L1", "secret printed in a build log many people can read", 25))
        if f["used_unknown_ip"]:
            out.append(_f("L2", "secret used from a network we do not own", 45))
        if f["can_move_money"]:
            out.append(_f("L3", "the key can move money", 25))
    elif k == "agent_pr":
        if f["opens_egress"]:
            out.append(_f("G1", "pull request opens outbound network access to any host", 30))
        if f["removes_auth_test"]:
            out.append(_f("G2", "pull request deletes an authorization test", 30))
        if not f["human_review"]:
            out.append(_f("G3", "no human has reviewed it", 15))
        if f["touches_payments"]:
            out.append(_f("G4", "it changes the payments service", 10))
    return out


def score(fs: list[dict]) -> int:
    return sum(x["points"] for x in fs)


def verdict_for(points: int) -> str:
    return "malicious" if points >= MALICIOUS_AT else "needs_human" if points >= HUMAN_AT else "benign"


def baseline_flags(alert: dict) -> bool:
    """The single-signal rule a team would have written first, one per alert kind."""
    k, f = alert["kind"], alert["fields"]
    return {
        "agent_refund": lambda: f["amount"] > f["limit"],
        "takeover": lambda: f["email_changed"],
        "bot_traffic": lambda: f["rpm"] >= 5 * f["baseline_rpm"],
        "cloud_iam": lambda: f["change"] == "admin_policy",
        "cluster_rbac": lambda: f["role"] == "cluster-admin",
        "offboarding": lambda: f["downloads_mb"] >= 100,
        "secret_leak": lambda: f["used_unknown_ip"],
        "agent_pr": lambda: f["opens_egress"],
    }[k]()
