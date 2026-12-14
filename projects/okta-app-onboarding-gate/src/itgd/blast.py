"""Change blast radius: who loses access if a proposed policy goes live."""
from itgd.tenant import BREAK_GLASS, IDP_USERS

CHANGES = {
    "c1": {"title": "Require phishing-resistant sign-in (WebAuthn only) for every app", "kind": "factor_only",
           "factors": ["webauthn"]},
    "c2": {"title": "Block unmanaged devices from every app", "kind": "device_managed"},
    "c4": {"title": "Make push approval the only factor and retire hardware keys", "kind": "factor_only",
           "factors": ["push"]},
    "c3": {"title": "Cut session lifetime from 12 hours to 8", "kind": "session", "minutes": 480},
}
STAGE_PCT = 10


def locked_out(change: dict, users=IDP_USERS) -> list[dict]:
    out = []
    for u in users.values():
        if u["status"] != "ACTIVE":
            continue
        if change["kind"] == "factor_only" and not set(u["authenticators"]) & set(change["factors"]):
            out.append({"user": u["id"], "why": f"enrolled {u['authenticators']}, no {change['factors'][0]}"})
        elif change["kind"] == "device_managed" and not u["managed_device"]:
            out.append({"user": u["id"], "why": "last sign-in from an unmanaged device"})
    return out


def simulate(change_id: str, users=IDP_USERS) -> dict:
    change = CHANGES[change_id]
    lost = locked_out(change, users)
    n = sum(u["status"] == "ACTIVE" for u in users.values())
    pct = round(100 * len(lost) / n, 1)
    bg = sorted(set(BREAK_GLASS) & {x["user"] for x in lost})
    if bg:
        verdict, why = "block", f"locks out break-glass account(s) {', '.join(bg)}: nobody could recover the tenant"
    elif pct > STAGE_PCT:
        verdict, why = "stage", f"{len(lost)} of {n} accounts ({pct}%) would be locked out, above the {STAGE_PCT}% threshold: enroll first, enforce after"
    else:
        verdict, why = "allow", f"{len(lost)} of {n} accounts ({pct}%) affected, within the {STAGE_PCT}% threshold"
    plan = []
    if verdict == "stage":
        plan = [f"Week 1: audit-only mode, notify the {len(lost)} affected users: " + ", ".join(x["user"] for x in lost),
                "Week 2: require enrollment at next sign-in", "Week 3: enforce for admins and engineering",
                "Week 4: enforce for everyone, keep break-glass excluded and tested"]
    return {"id": change_id, "title": change["title"], "active": n, "locked_out": lost, "pct": pct,
            "break_glass_hit": bg, "verdict": verdict, "why": why, "plan": plan}
